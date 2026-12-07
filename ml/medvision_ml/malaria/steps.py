"""Pipeline steps. Run them in order with `python -m medvision_ml.malaria <step> --config configs/malaria.json`.

  verify        check the frozen manifests, image files, labels and patient separation
  resize-study  save side-by-side images at candidate input sizes (input-size decision evidence)
  train         fit the CNN on TRAIN, select the best epoch on VALIDATION loss
  fit-safety    on VALIDATION: temperature, threshold, abstention band; on TRAIN: quality gate and OOD statistics
  robustness    VALIDATION performance under blur, lighting, stain, compression, noise and resolution changes
  cam-audit     explanation maps for correct and incorrect VALIDATION cases + background-attention check
  evaluate-test the one-time, logged evaluation on the sealed TEST set (needs --confirm)
  export        ONNX + parity check + model card into backend/model_store/malaria/
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import numpy as np

from ..common import metrics as M
from ..common import safety as S
from ..common.backend_bridge import fit_quality_gate, image_features, QualityGate
from ..common.repro import environment_record, git_commit, now_iso, read_json, set_seed, sha256_file, write_json
from . import data as D

log = logging.getLogger("medvision.malaria")
REPO_ROOT = Path(__file__).resolve().parents[3]


def _out(cfg: dict) -> Path:
    return D.output_dir(cfg)


def _require(path: Path, step: str) -> Path:
    if not path.exists():
        raise SystemExit(f"Missing {path.name}. Run the '{step}' step first.")
    return path


# --------------------------------------------------------------------------- verify
def verify(cfg: dict) -> dict:
    names = [cfg["train_manifest"], cfg["validation_manifest"], cfg["test_manifest"]]
    checksums = D.verify_manifest_checksums(cfg, names)
    index = D.build_image_index(D.project_path(cfg, "images_dir"))
    train = D.load_split(cfg, "train", index)
    val = D.load_split(cfg, "validation", index)
    # The test manifest is checksum-verified above, and only its patient IDs are read here (for the leakage
    # check). Its labels and images are not loaded until evaluate-test.
    header, rows = D.read_manifest(D.project_path(cfg, "manifests_dir") / cfg["test_manifest"])
    test_patients = {str(r[D.detect_columns(header, cfg)["patient"]]).strip() for r in rows}
    fake_test = [D.Record(Path("."), "", 0, p) for p in test_patients]
    D.check_patient_disjoint({"train": train, "validation": val, "test": fake_test})

    def describe(recs: list[D.Record]) -> dict:
        pos = sum(r.label for r in recs)
        return {"images": len(recs), "parasitized": pos, "uninfected": len(recs) - pos, "patients": len({r.patient for r in recs})}

    report = {
        "verified_at": now_iso(),
        "manifest_sha256": checksums,
        "train": describe(train),
        "validation": describe(val),
        "test": {"images": len(rows), "patients": len(test_patients), "note": "labels sealed until evaluate-test"},
        "patient_overlap": "none",
    }
    write_json(_out(cfg) / "verify_report.json", report)
    return report


# --------------------------------------------------------------------------- resize study
def resize_study(cfg: dict, sizes: tuple[int, ...] = (64, 96, 128, 160), n: int = 8) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    train = D.load_split(cfg, "train")
    rng = np.random.default_rng(cfg["seed"])
    pos = [r for r in train if r.label == 1]
    picks = [pos[i] for i in rng.choice(len(pos), size=min(n, len(pos)), replace=False)]
    fig, axes = plt.subplots(len(picks), len(sizes) + 1, figsize=(2.2 * (len(sizes) + 1), 2.2 * len(picks)))
    for row, r in enumerate(picks):
        img = D.load_image(r.path)
        axes[row, 0].imshow(img)
        axes[row, 0].set_title(f"original {img.width}x{img.height}", fontsize=7)
        for col, s in enumerate(sizes, start=1):
            axes[row, col].imshow(img.resize((s, s), Image.Resampling.BILINEAR))
            axes[row, col].set_title(f"{s}x{s}", fontsize=7)
    for ax in axes.flat:
        ax.axis("off")
    path = _out(cfg) / "resize_study_parasitized.png"
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    dims = np.asarray([D.load_image(r.path).size for r in train[:: max(1, len(train) // 2000)]])
    write_json(_out(cfg) / "resize_study.json", {
        "sizes_compared": sizes,
        "train_width_quantiles": np.quantile(dims[:, 0], [0.01, 0.25, 0.5, 0.75, 0.99]).tolist(),
        "train_height_quantiles": np.quantile(dims[:, 1], [0.01, 0.25, 0.5, 0.75, 0.99]).tolist(),
        "figure": path.name,
    })
    return path


# --------------------------------------------------------------------------- train
def train(cfg: dict) -> dict:
    import torch
    from torch import nn

    from .engine import CellDataset, make_loader, predict, save_checkpoint
    from .model import MalariaCellCNN, count_parameters

    out = _out(cfg)
    set_seed(cfg["seed"])
    torch.set_num_threads(max(1, torch.get_num_threads()))
    index = D.build_image_index(D.project_path(cfg, "images_dir"))
    train_recs = D.load_split(cfg, "train", index)
    val_recs = D.load_split(cfg, "validation", index)

    norm_path = out / "normalization.json"
    if cfg["preprocessing"].get("normalization") == "train_channel_stats":
        if not norm_path.exists():
            log.info("Computing channel mean/std on %d TRAINING images ...", len(train_recs))
            mean, std = D.compute_channel_stats(train_recs, cfg)
            write_json(norm_path, {"mean": mean, "std": std, "source": "training split only", "computed_at": now_iso()})
        norm = read_json(norm_path)
    else:
        norm = {"mean": None, "std": None}
    pre = D.preprocessing_config(cfg, norm["mean"], norm["std"])

    t = cfg["training"]
    train_ds = CellDataset(train_recs, pre, aug=t["augmentation"], seed=cfg["seed"])
    val_ds = CellDataset(val_recs, pre)
    train_loader = make_loader(train_ds, t["batch_size"], True, t["num_workers"], cfg["seed"])
    val_loader = make_loader(val_ds, t["batch_size"], False, t["num_workers"], cfg["seed"])

    model = MalariaCellCNN(tuple(cfg["model"]["widths"]), cfg["model"]["dropout"])
    # channels_last: same maths, ~25% faster convolutions on x86 CPUs (memory layout only).
    fast = bool(t.get("channels_last", False))
    if fast:
        model = model.to(memory_format=torch.channels_last)
    min_delta = float(t.get("early_stopping_min_delta", 1e-4))
    optimiser = torch.optim.AdamW(model.parameters(), lr=t["learning_rate"], weight_decay=t["weight_decay"])
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimiser, mode="min", factor=0.5, patience=2)
    loss_fn = nn.BCEWithLogitsLoss()

    history: list[dict] = []
    # best_loss: lowest validation loss so far (best.pt is saved on ANY decrease).
    # reference: loss at the last improvement larger than min_delta; only those reset the patience counter,
    # so tiny gains (noise) cannot keep training running for hours.
    best_loss, best_epoch, waited, reference = float("inf"), -1, 0, float("inf")
    log.info("Model has %s trainable parameters", f"{count_parameters(model):,}")
    for epoch in range(1, t["epochs"] + 1):
        started = time.time()
        model.train()
        train_ds.epoch = epoch
        total, correct, loss_sum = 0, 0, 0.0
        for x, y in train_loader:
            if fast:
                x = x.contiguous(memory_format=torch.channels_last)
            optimiser.zero_grad(set_to_none=True)
            logit = model(x).squeeze(1)
            loss = loss_fn(logit, y)
            loss.backward()
            optimiser.step()
            loss_sum += loss.item() * len(y)
            correct += ((logit > 0).float() == y).sum().item()
            total += len(y)
        val = predict(model, val_loader)
        val_loss = float(loss_fn(torch.from_numpy(val["logits"]), torch.from_numpy(val["labels"]).float()))
        val_probs = S.sigmoid(val["logits"])
        row = {
            "epoch": epoch,
            "train_loss": loss_sum / total,
            "train_accuracy": correct / total,
            "val_loss": val_loss,
            "val_accuracy": float(((val_probs >= 0.5) == val["labels"]).mean()),
            "val_auroc": M.auroc(val["labels"], val_probs),
            "learning_rate": optimiser.param_groups[0]["lr"],
            "seconds": round(time.time() - started, 1),
        }
        history.append(row)
        write_json(out / "training_history.json", history)
        log.info("epoch %02d  train_loss %.4f  val_loss %.4f  val_acc %.4f  val_auroc %.4f  (%.0fs)",
                 epoch, row["train_loss"], val_loss, row["val_accuracy"], row["val_auroc"], row["seconds"])
        scheduler.step(val_loss)
        if val_loss < best_loss:
            best_loss, best_epoch = val_loss, epoch
            save_checkpoint(out / "best.pt", model, cfg, norm, epoch, row)
        if val_loss < reference - min_delta:
            reference, waited = val_loss, 0
        else:
            waited += 1
            if waited >= t["early_stopping_patience"]:
                log.info("Early stopping: validation loss has not improved by more than %g for %d epochs.", min_delta, waited)
                break
    save_checkpoint(out / "last.pt", model, cfg, norm, epoch, history[-1])
    record = {
        "finished_at": now_iso(),
        "best_epoch": best_epoch,
        "best_val_loss": best_loss,
        "epochs_run": len(history),
        "config": {k: v for k, v in cfg.items() if not k.startswith("_")},
        "environment": environment_record(),
        "git_commit": git_commit(REPO_ROOT),
        "manifest_sha256": D.verify_manifest_checksums(cfg, [cfg["train_manifest"], cfg["validation_manifest"]]),
        "best_checkpoint_sha256": sha256_file(out / "best.pt"),
    }
    write_json(out / "training_record.json", record)
    return record


# --------------------------------------------------------------------------- shared inference
def _model_and_pre(cfg: dict):
    from .engine import load_checkpoint
    model, ckpt = load_checkpoint(_require(_out(cfg) / "best.pt", "train"))
    pre = D.preprocessing_config(cfg, ckpt["norm"]["mean"], ckpt["norm"]["std"])
    return model, pre, ckpt


def _predict_records(model, pre, records, cfg, perturb=None) -> dict:
    from .engine import CellDataset, make_loader, predict
    # Perturbation functions are closures and cannot be sent to worker processes on macOS (spawn); use the main process.
    workers = 0 if perturb is not None else cfg["training"]["num_workers"]
    loader = make_loader(CellDataset(records, pre, perturb=perturb), cfg["training"]["batch_size"], False, workers, cfg["seed"])
    return predict(model, loader)


# --------------------------------------------------------------------------- fit-safety
def fit_safety(cfg: dict) -> dict:
    s = cfg["safety"]
    model, pre, _ = _model_and_pre(cfg)
    index = D.build_image_index(D.project_path(cfg, "images_dir"))
    train_recs = D.load_split(cfg, "train", index)
    val_recs = D.load_split(cfg, "validation", index)

    log.info("Scoring validation and training sets ...")
    val = _predict_records(model, pre, val_recs, cfg)
    trn = _predict_records(model, pre, train_recs, cfg)
    groups = np.asarray([r.patient for r in val_recs])

    raw_probs = S.sigmoid(val["logits"])
    temperature = S.fit_temperature(val["logits"], val["labels"])
    probs = S.sigmoid(val["logits"] / temperature)
    threshold = S.threshold_for_sensitivity(val["labels"], probs, s["target_sensitivity"])
    band = S.fit_abstention_band(val["labels"], probs, threshold, s["confident_sensitivity"],
                                 s["confident_specificity"], s["max_abstention"])

    ood_stats = S.fit_mahalanobis(trn["features"], trn["labels"])
    val_dist = S.mahalanobis_distance(val["features"], ood_stats)
    ood_threshold = float(np.quantile(val_dist, s["ood_quantile"]))
    np.savez(_out(cfg) / "ood_stats.npz", means=ood_stats["means"], precision=ood_stats["precision"])

    gate_cfg = cfg.get("quality_gate", {})
    rows = [image_features(D.load_image(r.path)) for r in train_recs]
    if gate_cfg.get("include_augmented_copies"):
        # Accept the image-quality range the model was TRAINED on (its augmentation envelope), not only the
        # narrow range of one microscope. The robustness step then checks the model is safe across that range.
        log.info("Fitting input quality gate on training images + one augmented copy each ...")
        aug = {k: v for k, v in cfg["training"]["augmentation"].items() if k not in ("flips", "rotate90")}
        rng = np.random.default_rng(cfg["seed"])
        rows += [image_features(D.augment(D.load_image(r.path), rng, aug)) for r in train_recs]
    else:
        log.info("Fitting input quality gate on training images ...")
    gate = fit_quality_gate(rows, margin=float(gate_cfg.get("margin", 0.10)))
    val_gate_pass = np.asarray([gate.check(D.load_image(r.path))[0] for r in val_recs])

    report = {
        "fitted_at": now_iso(),
        "fitted_on": "validation split (temperature, threshold, abstention, OOD threshold); training split (quality gate, OOD statistics)",
        "temperature": temperature,
        "threshold": threshold,
        "target_sensitivity": s["target_sensitivity"],
        "abstention": band,
        "ood": {"method": "class-conditional Mahalanobis on pooled final features", "max_distance": ood_threshold,
                "quantile": s["ood_quantile"], "validation_flag_rate": float((val_dist > ood_threshold).mean())},
        "quality_gate": gate.to_dict(),
        "quality_gate_fit": {"include_augmented_copies": bool(gate_cfg.get("include_augmented_copies")),
                             "margin": float(gate_cfg.get("margin", 0.10))},
        "quality_gate_validation_pass_rate": float(val_gate_pass.mean()),
        "validation_metrics_raw": M.summary(val["labels"], raw_probs, 0.5),
        "validation_metrics_calibrated": M.summary(val["labels"], probs, threshold),
        "validation_ci_95": M.cluster_bootstrap_ci(val["labels"], probs, groups, threshold, n_boot=min(500, s["bootstrap_samples"])),
        "validation_reliability": M.reliability_table(val["labels"], probs),
        "prevalence_adjusted_examples": [
            M.prevalence_adjusted_predictive_values(*[M.summary(val["labels"], probs, threshold)[k] for k in ("sensitivity", "specificity")], p)
            for p in (0.01, 0.05, 0.20)
        ],
    }
    write_json(_out(cfg) / "safety.json", report)
    _plot_reliability(cfg, val["labels"], raw_probs, probs)
    return report


def _plot_reliability(cfg: dict, y: np.ndarray, raw: np.ndarray, cal: np.ndarray) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    for probs, name in ((raw, "before calibration"), (cal, "after temperature scaling")):
        rows = [r for r in M.reliability_table(y, probs) if r["n"]]
        ax.plot([r["mean_predicted"] for r in rows], [r["observed_rate"] for r in rows], marker="o", label=name)
    ax.plot([0, 1], [0, 1], "--", color="grey", label="perfect calibration")
    ax.set_xlabel("Predicted probability (Parasitized)")
    ax.set_ylabel("Observed fraction Parasitized")
    ax.set_title("Validation reliability")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(_out(cfg) / "reliability_validation.png", dpi=130)
    plt.close(fig)


def _decide(probs: np.ndarray, dist: np.ndarray, safety: dict) -> np.ndarray:
    """0 = assessed, 1 = abstained (uncertain), 2 = abstained (out of distribution)."""
    status = np.zeros(len(probs), dtype=int)
    band = safety["abstention"]
    status[(probs >= band["low"]) & (probs < band["high"])] = 1
    status[dist > safety["ood"]["max_distance"]] = 2
    return status


# --------------------------------------------------------------------------- robustness
def perturbations() -> dict:
    from PIL import Image, ImageEnhance, ImageFilter
    import io

    def jpeg(q):
        def f(im):
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=q)
            buf.seek(0)
            return Image.open(buf).convert("RGB")
        return f

    def noise(sigma):
        def f(im):
            a = np.asarray(im, dtype=np.float32)
            rng = np.random.default_rng(int(a.sum()) % 2**32)
            return Image.fromarray(np.clip(a + rng.normal(0, sigma, a.shape), 0, 255).astype(np.uint8))
        return f

    def hue(shift):
        def f(im):
            h, s, v = im.convert("HSV").split()
            h = h.point(lambda x: (x + int(shift * 255)) % 256)
            return Image.merge("HSV", (h, s, v)).convert("RGB")
        return f

    def downscale(factor):
        return lambda im: im.resize((max(8, int(im.width * factor)), max(8, int(im.height * factor))), Image.Resampling.BILINEAR).resize(im.size, Image.Resampling.BILINEAR)

    return {
        "none": None,
        "blur_radius_1": lambda im: im.filter(ImageFilter.GaussianBlur(1)),
        "blur_radius_2": lambda im: im.filter(ImageFilter.GaussianBlur(2)),
        "darker_30pct": lambda im: ImageEnhance.Brightness(im).enhance(0.7),
        "brighter_30pct": lambda im: ImageEnhance.Brightness(im).enhance(1.3),
        "low_contrast": lambda im: ImageEnhance.Contrast(im).enhance(0.7),
        "stain_weaker": lambda im: ImageEnhance.Color(im).enhance(0.6),
        "stain_stronger": lambda im: ImageEnhance.Color(im).enhance(1.4),
        "hue_shift_plus": hue(0.05),
        "hue_shift_minus": hue(-0.05),
        "jpeg_q30": jpeg(30),
        "noise_sigma10": noise(10),
        "half_resolution": downscale(0.5),
    }


def robustness(cfg: dict) -> dict:
    model, pre, _ = _model_and_pre(cfg)
    safety = read_json(_require(_out(cfg) / "safety.json", "fit-safety"))
    stats = dict(np.load(_out(cfg) / "ood_stats.npz"))
    gate = QualityGate.from_dict(safety["quality_gate"])
    val_recs = D.load_split(cfg, "validation")
    results = {}
    for name, fn in perturbations().items():
        log.info("Robustness: %s", name)
        pred = _predict_records(model, pre, val_recs, cfg, perturb=fn)
        probs = S.sigmoid(pred["logits"] / safety["temperature"])
        dist = S.mahalanobis_distance(pred["features"], stats)
        status = _decide(probs, dist, safety)
        gate_ok = np.asarray([gate.check(fn(D.load_image(r.path)) if fn else D.load_image(r.path))[0] for r in val_recs])
        assessed = status == 0
        answered = assessed & gate_ok  # what the platform would actually return a label for
        results[name] = {
            "all_cases": M.summary(pred["labels"], probs, safety["threshold"]),
            "assessed_cases": M.summary(pred["labels"][assessed], probs[assessed], safety["threshold"]) if assessed.any() else None,
            "abstained_uncertain": float((status == 1).mean()),
            "abstained_ood": float((status == 2).mean()),
            "quality_gate_rejected": float(1 - gate_ok.mean()),
            # System level = quality gate -> OOD check -> abstention band, as in production.
            "system": {
                "coverage": float(answered.mean()),
                "answered": int(answered.sum()),
                **({k: v for k, v in M.summary(pred["labels"][answered], probs[answered], safety["threshold"]).items()
                    if k in ("sensitivity", "specificity", "ppv", "npv", "accuracy")} if answered.sum() >= 20 else {}),
            },
        }
    write_json(_out(cfg) / "robustness.json", results)
    return results


# --------------------------------------------------------------------------- cam audit
def cam_audit(cfg: dict, per_group: int = 6) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import torch
    from PIL import Image

    from .engine import cam_for

    model, pre, _ = _model_and_pre(cfg)
    safety = read_json(_require(_out(cfg) / "safety.json", "fit-safety"))
    val_recs = D.load_split(cfg, "validation")
    pred = _predict_records(model, pre, val_recs, cfg)
    probs = S.sigmoid(pred["logits"] / safety["temperature"])
    y, t = pred["labels"], safety["threshold"]
    groups = {
        "true_positive": np.flatnonzero((probs >= t) & (y == 1)),
        "false_negative": np.flatnonzero((probs < t) & (y == 1)),
        "false_positive": np.flatnonzero((probs >= t) & (y == 0)),
        "true_negative": np.flatnonzero((probs < t) & (y == 0)),
    }
    rng = np.random.default_rng(cfg["seed"])
    background_share: dict[str, float | None] = {}
    fig, axes = plt.subplots(len(groups), per_group, figsize=(1.9 * per_group, 2.1 * len(groups)))
    for gi, (name, idx) in enumerate(groups.items()):
        chosen = rng.choice(idx, size=min(per_group, len(idx)), replace=False) if len(idx) else []
        shares = []
        all_idx = idx[: 400]
        for j in all_idx:
            img = D.load_image(val_recs[j].path)
            x = torch.from_numpy(D.preprocess_for(img, pre))
            cam = cam_for(model, x)[0]
            cam_big = np.asarray(Image.fromarray((cam * 255).astype(np.uint8)).resize(img.size, Image.Resampling.BILINEAR), dtype=np.float32)
            bg = (np.asarray(img) < 20).all(axis=2)
            shares.append(float(cam_big[bg].sum() / max(cam_big.sum(), 1e-6)))
        background_share[name] = float(np.mean(shares)) if shares else None
        for k in range(per_group):
            ax = axes[gi, k]
            ax.axis("off")
            if k < len(chosen):
                j = int(chosen[k])
                img = D.load_image(val_recs[j].path)
                cam = cam_for(model, torch.from_numpy(D.preprocess_for(img, pre)))[0]
                ax.imshow(img)
                ax.imshow(Image.fromarray((cam * 255).astype(np.uint8)).resize(img.size, Image.Resampling.BILINEAR), cmap="viridis", alpha=0.45)
                ax.set_title(f"{name.replace('_', ' ')}\np={probs[j]:.2f}", fontsize=6)
    fig.tight_layout()
    fig.savefig(_out(cfg) / "cam_audit_validation.png", dpi=140)
    plt.close(fig)
    report = {
        "counts": {k: int(len(v)) for k, v in groups.items()},
        "mean_attention_on_black_background": background_share,
        "interpretation": "Values near 0 mean the model attends to the cell, not the black padding. "
                          "High values (e.g. > 0.2) suggest a shortcut and need investigation.",
    }
    write_json(_out(cfg) / "cam_audit.json", report)
    return report


# --------------------------------------------------------------------------- evaluate-test (sealed)
def evaluate_test(cfg: dict, confirm: bool, reason: str | None = None) -> dict:
    out = _out(cfg)
    access_log = out / "test_access_log.jsonl"
    if not confirm:
        raise SystemExit("Refusing to unseal the test set without --confirm. Do this once, after every "
                         "model, threshold and preprocessing decision is frozen.")
    # The seal covers ALL rounds: looking at the test set with one model and then another is still two looks.
    earlier = [p for p in out.parent.glob("*/test_access_log.jsonl") if p.parent.resolve() != out.resolve()]
    if (access_log.exists() or earlier) and not reason:
        where = access_log if access_log.exists() else earlier[0]
        raise SystemExit(f"The test set has already been evaluated (see {where}). Re-running "
                         "requires --reason explaining why; every access is recorded and must be reported.")
    safety = read_json(_require(out / "safety.json", "fit-safety"))
    model, pre, _ = _model_and_pre(cfg)
    entry = {"accessed_at": now_iso(), "git_commit": git_commit(REPO_ROOT), "reason": reason or "first and final evaluation",
             "best_checkpoint_sha256": sha256_file(out / "best.pt"), "safety_sha256": sha256_file(out / "safety.json"),
             "test_manifest_sha256": D.verify_manifest_checksums(cfg, [cfg["test_manifest"]])[cfg["test_manifest"]]}
    with open(access_log, "a") as fh:
        fh.write(json.dumps(entry) + "\n")

    test_recs = D.load_split(cfg, "test", unseal=True)
    pred = _predict_records(model, pre, test_recs, cfg)
    stats = dict(np.load(out / "ood_stats.npz"))
    probs = S.sigmoid(pred["logits"] / safety["temperature"])
    dist = S.mahalanobis_distance(pred["features"], stats)
    status = _decide(probs, dist, safety)
    groups = np.asarray([r.patient for r in test_recs])
    y, t = pred["labels"], safety["threshold"]
    assessed = status == 0
    per_patient = []
    for pid in np.unique(groups):
        m = groups == pid
        c = M.confusion_at(y[m], probs[m], t)
        per_patient.append({"patient": str(pid), "images": int(m.sum()), "false_negatives": c.fn, "false_positives": c.fp})
    allc = M.summary(y, probs, t)
    report = {
        "evaluated_at": entry["accessed_at"],
        "unit_of_analysis": "single cell-crop image (research task); not a patient-level diagnosis",
        "n_images": int(len(y)),
        "n_patients": int(len(np.unique(groups))),
        "all_cases": allc,
        "all_cases_ci_95": M.cluster_bootstrap_ci(y, probs, groups, t, n_boot=cfg["safety"]["bootstrap_samples"]),
        "abstention": {"uncertain": float((status == 1).mean()), "out_of_distribution": float((status == 2).mean()),
                       "coverage": float(assessed.mean())},
        "assessed_cases": M.summary(y[assessed], probs[assessed], t) if assessed.any() else None,
        "assessed_cases_ci_95": M.cluster_bootstrap_ci(y[assessed], probs[assessed], groups[assessed], t,
                                                       n_boot=cfg["safety"]["bootstrap_samples"]) if assessed.any() else None,
        "prevalence_adjusted_examples": [M.prevalence_adjusted_predictive_values(allc["sensitivity"], allc["specificity"], p) for p in (0.01, 0.05, 0.20)],
        "per_patient_errors": sorted(per_patient, key=lambda r: -(r["false_negatives"] + r["false_positives"]))[:30],
        "reliability": M.reliability_table(y, probs),
    }
    write_json(out / "test_report.json", report)
    return report


# --------------------------------------------------------------------------- export
def export(cfg: dict, model_store: Path | None = None) -> Path:
    import onnx
    import onnxruntime as ort
    import torch

    from .model import ExportWrapper

    out = _out(cfg)
    safety = read_json(_require(out / "safety.json", "fit-safety"))
    model, pre, ckpt = _model_and_pre(cfg)
    dest = (model_store or REPO_ROOT / "backend" / "model_store" / "malaria")
    dest.mkdir(parents=True, exist_ok=True)
    h, w = cfg["preprocessing"]["input_size"]
    onnx_path = dest / "model.onnx"
    import inspect
    extra = {"dynamo": False} if "dynamo" in inspect.signature(torch.onnx.export).parameters else {}  # classic exporter on newer torch
    torch.onnx.export(ExportWrapper(model).eval(), torch.zeros(1, 3, h, w), str(onnx_path), opset_version=17,
                      input_names=["input"], output_names=["logit", "features"],
                      dynamic_axes={"input": {0: "batch"}, "logit": {0: "batch"}, "features": {0: "batch"}}, **extra)
    onnx.checker.check_model(onnx.load(str(onnx_path)))

    # Parity: ONNX runtime must reproduce PyTorch on real validation images.
    val_recs = D.load_split(cfg, "validation")[:64]
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    max_diff = 0.0
    for r in val_recs:
        x = D.preprocess_for(D.load_image(r.path), pre)
        with torch.inference_mode():
            tl, tf = model.forward_with_features(torch.from_numpy(x))
        ol, of = sess.run(None, {"input": x})
        max_diff = max(max_diff, float(np.abs(ol - tl.numpy()).max()), float(np.abs(of - tf.numpy()).max()))
    if max_diff > 1e-3:
        raise SystemExit(f"ONNX parity check failed: max abs difference {max_diff:.2e}")

    stats = np.load(out / "ood_stats.npz")
    np.savez(dest / "ood_stats.npz", means=stats["means"], precision=stats["precision"])
    history = read_json(out / "training_history.json")
    record = read_json(out / "training_record.json")
    test = read_json(out / "test_report.json") if (out / "test_report.json").exists() else None
    verify_rep = read_json(out / "verify_report.json") if (out / "verify_report.json").exists() else {}
    vm = safety["validation_metrics_calibrated"]
    card = {
        "module": "malaria",
        "name": cfg["model_name"],
        "version": cfg["model_version"],
        "task": "cell_crop_classification",
        "framework": "onnx",
        "weights_file": "model.onnx",
        "weights_sha256": sha256_file(onnx_path),
        "labels": [cfg["negative_label"], cfg["positive_label"]],
        "positive_label": cfg["positive_label"],
        "output": "sigmoid_logit",
        "decision_threshold": safety["threshold"],
        "preprocessing": {"input_size": [h, w], "interpolation": pre.interpolation, "color_mode": pre.color_mode,
                          "scale": pre.scale, "mean": pre.mean, "std": pre.std},
        "preprocessing_version": f"{cfg['model_version']}-pre",
        "threshold_version": f"{cfg['model_version']}-thr",
        "onnx_outputs": {"logit": "logit", "features": "features"},
        "calibration": {"method": "temperature_scaling", "temperature": safety["temperature"], "fitted_on": "validation"},
        "abstention": {"low": safety["abstention"]["low"], "high": safety["abstention"]["high"],
                       "validation_rate": safety["abstention"]["abstention_rate"]},
        "ood": {"file": "ood_stats.npz", "max_distance": safety["ood"]["max_distance"], "method": safety["ood"]["method"]},
        "quality_gate": safety["quality_gate"],
        "cam": {"weights": model.classifier.weight[0].detach().numpy().round(6).tolist(),
                "bias": float(model.classifier.bias[0].detach())},
        "wording": {
            "object_assessed": "single microscopy cell crop",
            "positive": "Research model prediction for this cell crop: Parasitized class. Laboratory professional review required.",
            "negative": "Research model prediction for this cell crop: Uninfected class. This does not exclude malaria in the patient.",
            "unable": "Unable to assess this image.",
        },
        "dataset": {
            "name": "NIH Malaria Cell Images (frozen MedVision curation)",
            "split_strategy": "Patient-level, profile-stratified, seed 42",
            "train_images": verify_rep.get("train", {}).get("images"), "val_images": verify_rep.get("validation", {}).get("images"),
            "test_images": verify_rep.get("test", {}).get("images"),
            "train_patients": verify_rep.get("train", {}).get("patients"), "val_patients": verify_rep.get("validation", {}).get("patients"),
            "test_patients": verify_rep.get("test", {}).get("patients"),
        },
        "training": {"optimizer": "AdamW", "learning_rate": cfg["training"]["learning_rate"],
                     "batch_size": cfg["training"]["batch_size"], "epochs": record["epochs_run"], "best_epoch": record["best_epoch"],
                     "loss": "BCEWithLogitsLoss", "seed": cfg["seed"], "torch_version": record["environment"].get("torch"),
                     "git_commit": record.get("git_commit"), "onnx_parity_max_abs_diff": max_diff},
        "training_history": [{"epoch": r["epoch"], "train_loss": r["train_loss"], "val_loss": r["val_loss"],
                              "train_accuracy": r["train_accuracy"], "val_accuracy": r["val_accuracy"]} for r in history],
        "validation_metrics": {k: vm[k] for k in ("sensitivity", "specificity", "auroc", "auprc", "ece") if vm.get(k) is not None},
        "evaluation": None if test is None else {
            "split": "test", "evaluated_at": test["evaluated_at"], "n_images": test["n_images"], "n_patients": test["n_patients"],
            "metrics": {k: test["all_cases"][k] for k in ("sensitivity", "specificity", "ppv", "npv", "auroc", "auprc", "ece")},
            "confusion_matrix": {"labels": [cfg["negative_label"], cfg["positive_label"]],
                                 "matrix": [[test["all_cases"]["confusion"]["tn"], test["all_cases"]["confusion"]["fp"]],
                                            [test["all_cases"]["confusion"]["fn"], test["all_cases"]["confusion"]["tp"]]]},
            "notes": f"Patient-clustered 95% CIs in test_report.json. Abstention coverage {test['abstention']['coverage']:.3f}.",
        },
        "intended_use": "Research use only: classify a single segmented thin-smear red-blood-cell crop as Parasitized or "
                        "Uninfected. Not a patient diagnosis; not for clinical decisions.",
        "limitations": [
            "Trained on isolated cell crops, not whole slides or fields of view; a negative crop does not exclude malaria.",
            "Single public source; labels have not had independent expert microscopy review within this project.",
            "Patient groups come from mapping reconciliation, not clinical record verification.",
            "Balanced research data: predictive values at real-world prevalence differ (see prevalence-adjusted examples).",
            "Not validated on other microscopes, stains, cameras or laboratories; no species, stage or density output.",
        ],
        "released_at": now_iso()[:10],
    }
    write_json(dest / "model_card.json", card)
    return dest
