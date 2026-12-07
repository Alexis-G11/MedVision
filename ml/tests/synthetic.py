"""Build a tiny NIH-like dataset (same folder layout, manifests and checksum freeze) for testing the pipeline.

The images are drawn shapes, not real cells. They only prove the code runs end to end and that the
safety mechanics behave as designed; they say nothing about real model performance.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def draw_cell(rng: np.random.Generator, parasitized: bool) -> Image.Image:
    w, h = int(rng.integers(100, 150)), int(rng.integers(100, 150))
    im = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(im)
    base = np.array([214, 150, 160]) + rng.integers(-12, 12, 3)
    d.ellipse((6, 6, w - 6, h - 6), fill=tuple(int(v) for v in base))
    if parasitized:
        cx, cy = rng.integers(w // 3, 2 * w // 3), rng.integers(h // 3, 2 * h // 3)
        r = int(rng.integers(6, 11))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(110, 40, 120), width=3)
        d.ellipse((cx + r // 2, cy - r, cx + r, cy - r // 2), fill=(80, 20, 90))
    return im


def build(root: Path, patients=(("train", 14), ("validation", 6), ("test", 6)), per_patient: int = 20, seed: int = 0) -> Path:
    rng = np.random.default_rng(seed)
    images = root / "datasets/malaria/cell_images"
    manifests = root / "datasets/malaria/manifests"
    freeze = root / "datasets/malaria/curation_freeze"
    for p in (images / "Parasitized", images / "Uninfected", manifests, freeze):
        p.mkdir(parents=True, exist_ok=True)
    names = {"train": "malaria_train_manifest.csv", "validation": "malaria_validation_manifest.csv", "test": "malaria_test_manifest.csv"}
    pid = 0
    for split, n_pat in patients:
        rows = []
        for _ in range(n_pat):
            pid += 1
            for k in range(per_patient):
                label = "Parasitized" if k % 2 else "Uninfected"
                fname = f"C{pid}P{pid}thin_cell_{k}.png"
                draw_cell(rng, label == "Parasitized").save(images / label / fname)
                rows.append({"filename": fname, "label": label, "biological_patient_id": f"P{pid}", "split": split})
        with open(manifests / names[split], "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    lines = [f"{hashlib.sha256((manifests / n).read_bytes()).hexdigest()}  manifests/{n}" for n in names.values()]
    (freeze / "manifest_checksums.sha256").write_text("\n".join(lines) + "\n")
    return root


def config(root: Path, out: Path, base: str = "malaria.json") -> Path:
    cfg = json.loads((Path(__file__).resolve().parents[1] / "configs" / base).read_text())
    cfg.update(project_root=str(root), output_dir=str(out))
    cfg["preprocessing"]["input_size"] = [48, 48]
    cfg["model"]["widths"] = [8, 16, 16, 32]
    cfg["training"].update(epochs=3, batch_size=32, num_workers=0, early_stopping_patience=3)
    cfg["safety"]["bootstrap_samples"] = 50
    path = out / "config.json"
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg))
    return path
