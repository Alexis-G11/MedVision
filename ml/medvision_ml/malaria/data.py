"""Manifest-driven data access for the frozen NIH malaria cell-image curation.

Ground truth comes ONLY from the curated manifests (never from folder names alone), and the manifests
are verified against the curation-freeze checksums before anything is trained.

Test-set seal: `load_split("test", ...)` refuses to run unless the caller passes `unseal=True`, which only
the final evaluation step does, and that step records every access in a log.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

from ..common.backend_bridge import Preprocessing, preprocess
from ..common.repro import sha256_file

IMAGE_COLUMNS = ("image_path", "relative_path", "path", "filepath", "file_path", "filename", "image_filename",
                 "image_name", "file_name", "image", "file")
LABEL_COLUMNS = ("label", "class", "class_label", "category", "diagnosis", "label_name")
PATIENT_COLUMNS = ("biological_patient_id", "canonical_patient_id", "patient_id", "biological_patient", "patient")


class DataError(RuntimeError):
    pass


@dataclass(frozen=True)
class Record:
    path: Path
    filename: str
    label: int
    patient: str


# --- Config -----------------------------------------------------------------
def load_config(path: str | Path) -> dict:
    cfg = json.loads(Path(path).read_text())
    cfg["_config_path"] = str(Path(path).resolve())
    return cfg


def project_path(cfg: dict, key: str) -> Path:
    return (Path(cfg["project_root"]).expanduser() / cfg[key]).resolve()


def output_dir(cfg: dict) -> Path:
    out = Path(cfg["output_dir"])
    if not out.is_absolute():
        out = Path(cfg["project_root"]).expanduser() / out
    out.mkdir(parents=True, exist_ok=True)
    return out


# --- Manifests -----------------------------------------------------------------
def _pick(columns: list[str], wanted: str | None, candidates: tuple[str, ...], what: str) -> str:
    if wanted:
        if wanted not in columns:
            raise DataError(f"Configured {what} column '{wanted}' is not in the manifest columns {columns}.")
        return wanted
    lower = {c.lower(): c for c in columns}
    for cand in candidates:
        if cand in lower:
            return lower[cand]
    raise DataError(f"Could not find a {what} column among {columns}. Set columns.{what} in the config.")


def detect_columns(header: list[str], cfg: dict) -> dict[str, str]:
    cols = cfg.get("columns", {})
    return {
        "image": _pick(header, cols.get("image"), IMAGE_COLUMNS, "image"),
        "label": _pick(header, cols.get("label"), LABEL_COLUMNS, "label"),
        "patient": _pick(header, cols.get("patient"), PATIENT_COLUMNS, "patient"),
    }


def read_manifest(path: Path) -> tuple[list[str], list[dict]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        return list(reader.fieldnames or []), rows


def parse_label(value: str, cfg: dict) -> int:
    v = str(value).strip().lower()
    if v in (cfg["positive_label"].lower(), "1", "parasitized", "infected", "positive"):
        return 1
    if v in (cfg["negative_label"].lower(), "0", "uninfected", "negative"):
        return 0
    raise DataError(f"Unrecognised label value '{value}'.")


def build_image_index(images_dir: Path) -> dict[str, Path]:
    index: dict[str, Path] = {}
    for p in images_dir.rglob("*.png"):
        if p.name in index:
            raise DataError(f"Duplicate filename across folders: {p.name}. Ground truth would be ambiguous.")
        index[p.name] = p
    if not index:
        raise DataError(f"No PNG images found under {images_dir}.")
    return index


def verify_manifest_checksums(cfg: dict, names: list[str]) -> dict[str, str]:
    """Compare manifests against the curation freeze. Any mismatch stops the pipeline."""
    freeze = project_path(cfg, "freeze_dir") / cfg["manifest_checksum_file"]
    if not freeze.exists():
        raise DataError(f"Checksum file not found: {freeze}")
    expected: dict[str, str] = {}
    for line in freeze.read_text().splitlines():
        parts = line.strip().split()
        if len(parts) >= 2:
            expected[Path(parts[-1].lstrip("*")).name] = parts[0].lower()
    results = {}
    mdir = project_path(cfg, "manifests_dir")
    for name in names:
        if name not in expected:
            raise DataError(f"{name} is not listed in {freeze.name}; it was not part of the frozen curation.")
        actual = sha256_file(mdir / name)
        if actual != expected[name]:
            raise DataError(f"Checksum mismatch for {name}: the frozen manifest has changed since curation.")
        results[name] = actual
    return results


def load_split(cfg: dict, split: str, index: dict[str, Path] | None = None, unseal: bool = False) -> list[Record]:
    if split == "test" and not unseal:
        raise DataError("The test set is sealed. Only the final evaluation step may read it.")
    name = {"train": cfg["train_manifest"], "validation": cfg["validation_manifest"], "test": cfg["test_manifest"]}[split]
    header, rows = read_manifest(project_path(cfg, "manifests_dir") / name)
    cols = detect_columns(header, cfg)
    images_dir = project_path(cfg, "images_dir")
    index = index if index is not None else build_image_index(images_dir)
    records = []
    for r in rows:
        raw = r[cols["image"]].strip()
        name_only = Path(raw).name
        candidate = images_dir / raw
        path = candidate if candidate.is_file() else index.get(name_only)
        if path is None:
            raise DataError(f"Image listed in {name} not found on disk: {raw}")
        records.append(Record(path=path, filename=name_only, label=parse_label(r[cols["label"]], cfg),
                              patient=str(r[cols["patient"]]).strip()))
    return records


def check_patient_disjoint(splits: dict[str, list[Record]]) -> None:
    seen: dict[str, str] = {}
    for split, recs in splits.items():
        for pid in {r.patient for r in recs}:
            if pid in seen and seen[pid] != split:
                raise DataError(f"Patient {pid} appears in both {seen[pid]} and {split}: data leakage.")
            seen[pid] = split


# --- Preprocessing & augmentation ------------------------------------------------
def preprocessing_config(cfg: dict, mean: list[float] | None, std: list[float] | None) -> Preprocessing:
    p = cfg["preprocessing"]
    return Preprocessing(input_size=tuple(p["input_size"]), interpolation=p["interpolation"], color_mode=p["color_mode"],
                         scale=p["scale"], mean=mean, std=std)


def augment(image: Image.Image, rng: np.random.Generator, aug: dict) -> Image.Image:
    """Physically plausible changes for an isolated cell crop.

    Orientation (a cell has no "up"), light/stain variation, and - from round 2 - the acquisition
    degradations seen across microscopes and cameras: blur, JPEG compression, sensor noise, low resolution.
    Nothing here invents or removes structures inside the cell.
    """
    if aug.get("flips"):
        if rng.random() < 0.5:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if rng.random() < 0.5:
            image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    if aug.get("rotate90"):
        k = int(rng.integers(0, 4))
        if k:
            image = image.rotate(90 * k, expand=True)
    j = float(aug.get("color_jitter", 0))  # round 1: one value for brightness, contrast and saturation
    b, c, s = (float(aug.get(k, j)) for k in ("brightness", "contrast", "saturation"))
    if b > 0:
        image = ImageEnhance.Brightness(image).enhance(1 + rng.uniform(-b, b))
    if c > 0:
        image = ImageEnhance.Contrast(image).enhance(1 + rng.uniform(-c, c))
    if s > 0:
        image = ImageEnhance.Color(image).enhance(1 + rng.uniform(-s, s))
    if aug.get("degradations"):
        image = degrade(image, rng, aug["degradations"])
    return image


def degrade(image: Image.Image, rng: np.random.Generator, d: dict) -> Image.Image:
    """Random acquisition degradations, each applied independently with probability d["p"].

    Used for training augmentation AND to fit the input quality gate, so the gate accepts exactly the
    range of image quality the model was trained (and then validated) on. Output keeps the input size.
    """
    import io
    from PIL import ImageFilter
    p = float(d.get("p", 0.2))
    if d.get("downscale_min") and rng.random() < p:
        f = rng.uniform(float(d["downscale_min"]), 1.0)
        small = image.resize((max(8, round(image.width * f)), max(8, round(image.height * f))), Image.Resampling.BILINEAR)
        image = small.resize(image.size, Image.Resampling.BILINEAR)
    if d.get("blur_max_radius") and rng.random() < p:
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, float(d["blur_max_radius"]))))
    if d.get("noise_max_sigma") and rng.random() < p:
        a = np.asarray(image, dtype=np.float32)
        a = a + rng.normal(0, rng.uniform(1, float(d["noise_max_sigma"])), a.shape)
        image = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if d.get("jpeg_min_quality") and rng.random() < p:
        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=int(rng.integers(int(d["jpeg_min_quality"]), 96)))
        buf.seek(0)
        with Image.open(buf) as im:
            image = im.convert("RGB")
    return image


def load_image(path: Path) -> Image.Image:
    with Image.open(path) as im:
        return im.convert("RGB")


def compute_channel_stats(records: list[Record], cfg: dict) -> tuple[list[float], list[float]]:
    """Per-channel mean/std of the TRAINING images after resizing and scaling to [0, 1]."""
    pre = preprocessing_config(cfg, None, None)
    total = np.zeros(3)
    total_sq = np.zeros(3)
    n = 0
    for r in records:
        x = preprocess(load_image(r.path), pre)[0]  # (3, H, W)
        total += x.sum(axis=(1, 2))
        total_sq += (x.astype(np.float64) ** 2).sum(axis=(1, 2))
        n += x.shape[1] * x.shape[2]
    mean = total / n
    std = np.sqrt(total_sq / n - mean ** 2)
    return mean.round(6).tolist(), std.round(6).tolist()


def preprocess_for(image: Image.Image, pre: Preprocessing) -> np.ndarray:
    """Exactly the production preprocessing: returns a float32 batch [1, C, H, W]."""
    return preprocess(image, pre)
