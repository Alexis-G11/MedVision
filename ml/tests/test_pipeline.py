"""End-to-end and unit tests. Run from ml/:  python -m pytest -q"""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest

from medvision_ml.common import metrics as M
from medvision_ml.common import safety as S
from medvision_ml.malaria import data as D

from .synthetic import build, config


# --- metric formulas -----------------------------------------------------------
def test_auroc_and_ap_known_values():
    y = np.array([0, 0, 1, 1])
    s = np.array([0.1, 0.4, 0.35, 0.8])
    assert M.auroc(y, s) == pytest.approx(0.75)
    assert M.average_precision(y, s) == pytest.approx((1 / 1 + 2 / 3) / 2)
    assert M.auroc(y, np.array([0.5, 0.5, 0.5, 0.5])) == pytest.approx(0.5)


def test_threshold_metrics_and_prevalence_adjustment():
    c = M.Confusion(tp=90, fp=10, tn=90, fn=10)
    m = M.threshold_metrics(c)
    assert m["sensitivity"] == pytest.approx(0.9) and m["specificity"] == pytest.approx(0.9)
    adj = M.prevalence_adjusted_predictive_values(0.9, 0.9, 0.01)
    assert adj["ppv"] == pytest.approx(0.009 / (0.009 + 0.099), rel=1e-6)


def test_temperature_recovers_overconfidence():
    rng = np.random.default_rng(0)
    true_logits = rng.normal(0, 2, 20000)
    y = (rng.random(20000) < S.sigmoid(true_logits)).astype(int)
    t = S.fit_temperature(true_logits * 3, y)  # model 3x overconfident
    assert t == pytest.approx(3, rel=0.1)


def test_sensitivity_threshold_meets_target():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 5000)
    p = np.clip(y * 0.6 + rng.normal(0.2, 0.2, 5000), 0, 1)
    t = S.threshold_for_sensitivity(y, p, 0.97)
    assert M.threshold_metrics(M.confusion_at(y, p, t))["sensitivity"] >= 0.97


def test_abstention_band_respects_cap():
    rng = np.random.default_rng(2)
    y = rng.integers(0, 2, 4000)
    p = np.clip(y * 0.3 + rng.normal(0.35, 0.25, 4000), 0, 1)
    t = S.threshold_for_sensitivity(y, p, 0.95)
    band = S.fit_abstention_band(y, p, t, 0.995, 0.995, max_abstention=0.1)
    assert band["low"] <= t <= band["high"]
    assert band["abstention_rate"] <= 0.1 + 1e-9


def test_mahalanobis_flags_shifted_features():
    rng = np.random.default_rng(3)
    x = rng.normal(0, 1, (2000, 8))
    y = rng.integers(0, 2, 2000)
    stats = S.fit_mahalanobis(x, y)
    d_in = S.mahalanobis_distance(rng.normal(0, 1, (500, 8)), stats)
    d_out = S.mahalanobis_distance(rng.normal(6, 1, (500, 8)), stats)
    assert np.quantile(d_in, 0.99) < np.quantile(d_out, 0.01)


# --- data integrity ------------------------------------------------------------
def test_checksum_mismatch_and_test_seal(tmp_path):
    root = build(tmp_path / "proj", patients=(("train", 3), ("validation", 2), ("test", 2)), per_patient=4)
    cfg = D.load_config(config(root, tmp_path / "out"))
    with pytest.raises(D.DataError, match="sealed"):
        D.load_split(cfg, "test")
    manifest = root / "datasets/malaria/manifests/malaria_train_manifest.csv"
    manifest.write_text(manifest.read_text() + "\n")
    with pytest.raises(D.DataError, match="Checksum mismatch"):
        D.verify_manifest_checksums(cfg, [cfg["train_manifest"]])


def test_patient_leakage_detected():
    a = [D.Record(path=None, filename="a", label=1, patient="P1")]  # type: ignore[arg-type]
    b = [D.Record(path=None, filename="b", label=0, patient="P1")]  # type: ignore[arg-type]
    with pytest.raises(D.DataError, match="leakage"):
        D.check_patient_disjoint({"train": a, "validation": b})


# --- full pipeline on synthetic data -----------------------------------------------
@pytest.mark.slow
def test_full_pipeline_and_backend_inference(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("onnxruntime")
    from medvision_ml.malaria import steps

    root = build(tmp_path / "proj")
    cfg = D.load_config(config(root, tmp_path / "out"))
    rep = steps.verify(cfg)
    assert rep["patient_overlap"] == "none" and rep["train"]["patients"] == 14
    steps.resize_study(cfg, sizes=(32, 64), n=2)
    rec = steps.train(cfg)
    assert rec["best_epoch"] >= 1
    safety = steps.fit_safety(cfg)
    assert 0 < safety["temperature"] < 50
    assert safety["abstention"]["low"] <= safety["threshold"] <= safety["abstention"]["high"]
    rob = steps.robustness(cfg)
    assert "blur_radius_2" in rob
    assert {"coverage", "answered"} <= set(rob["none"]["system"])
    cam = steps.cam_audit(cfg, per_group=2)
    assert set(cam["counts"]) == {"true_positive", "false_negative", "false_positive", "true_negative"}

    # Round 2: same data, round-2 settings (augmentation with degradations, min_delta, channels_last, wider gate).
    cfg2 = D.load_config(config(root, tmp_path / "out_r2", base="malaria_r2.json"))
    assert cfg2["training"]["augmentation"]["degradations"] and cfg2["quality_gate"]["include_augmented_copies"]
    steps.train(cfg2)
    s2 = steps.fit_safety(cfg2)
    assert s2["quality_gate_fit"]["include_augmented_copies"] is True
    steps.robustness(cfg2)
    steps.cam_audit(cfg2, per_group=2)
    from medvision_ml.malaria.selection import compare
    decision = compare(cfg2, cfg, "r2.json", "r1.json")
    assert decision["chosen"] in ("candidate", "baseline") and set(decision["checks"]) == {
        "1_discrimination_kept", "2_safety_floor", "3_usefulness", "4_explanations"}
    assert (tmp_path / "model_selection.md").exists()
    # A wider gate must accept at least as many blurred images as the round-1 gate.
    r1 = json.loads((tmp_path / "out" / "robustness.json").read_text())
    r2 = json.loads((tmp_path / "out_r2" / "robustness.json").read_text())
    assert r2["blur_radius_1"]["quality_gate_rejected"] <= r1["blur_radius_1"]["quality_gate_rejected"]

    with pytest.raises(SystemExit):
        steps.evaluate_test(cfg, confirm=False)
    test = steps.evaluate_test(cfg, confirm=True)
    assert test["n_patients"] == 6
    with pytest.raises(SystemExit, match="already been evaluated"):
        steps.evaluate_test(cfg, confirm=True)
    with pytest.raises(SystemExit, match="already been evaluated"):  # the seal covers every round
        steps.evaluate_test(cfg2, confirm=True)
    store = tmp_path / "store"
    dest = steps.export(cfg, model_store=store / "malaria")
    card = json.loads((dest / "model_card.json").read_text())
    assert card["framework"] == "onnx" and card["evaluation"]["n_images"] == 120

    # The platform loads the exported package and runs the full safety flow on a new image.
    from PIL import Image

    from app.ml.registry import ModelRegistry
    reg = ModelRegistry(store)
    reg.load_all()
    loaded = reg.get("malaria")
    assert loaded.state == "deployed", loaded.error
    cell = Image.open(next((root / "datasets/malaria/cell_images/Parasitized").glob("*.png"))).convert("RGB")
    out = loaded.run(cell)
    assert out.status in ("result_available", "unable_to_assess")
    assert out.gradcam_png is not None or out.status == "unable_to_assess"
    junk = Image.new("RGB", (900, 600), (255, 255, 255))
    out = loaded.run(junk)
    assert out.status == "unable_to_assess" and out.reasons
    shutil.rmtree(tmp_path / "proj")


def test_degrade_keeps_size_and_is_reproducible():
    from PIL import Image
    im = Image.new("RGB", (120, 130), (200, 120, 150))
    d = {"p": 1.0, "blur_max_radius": 1.5, "jpeg_min_quality": 40, "noise_max_sigma": 10, "downscale_min": 0.5}
    a = D.degrade(im, np.random.default_rng(1), d)
    b = D.degrade(im, np.random.default_rng(1), d)
    assert a.size == im.size and np.array_equal(np.asarray(a), np.asarray(b))
    # round-1 settings (color_jitter only) still work unchanged
    assert D.augment(im, np.random.default_rng(0), {"flips": True, "rotate90": True, "color_jitter": 0.08}).mode == "RGB"
