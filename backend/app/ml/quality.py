"""Input quality gate: model-independent checks that an image looks like the data the model was validated on.

The SAME code computes the features during training (to fit the acceptable ranges on the training set)
and in production (to accept or refuse an upload), so the two can never drift apart.

A failed gate means the model is NOT run and the result is "unable to assess" with the reasons listed.
Passing the gate does not prove the image is suitable; it only removes clearly unsuitable inputs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageFilter

BACKGROUND_LEVEL = 20  # pixels darker than this in all channels count as background (NIH crops sit on black)

FEATURE_NAMES = ("width", "height", "aspect", "background_fraction", "foreground_luma_std", "sharpness")


def image_features(image: Image.Image) -> dict[str, float | list[float]]:
    rgb = image.convert("RGB")
    a = np.asarray(rgb, dtype=np.float32)
    h, w = a.shape[:2]
    background = (a < BACKGROUND_LEVEL).all(axis=2)
    fg = ~background
    fg_pixels = a[fg] if fg.any() else a.reshape(-1, 3)
    luma = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    lap = np.asarray(rgb.convert("L").filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    lap_fg = lap[fg] if fg.sum() > 16 else lap.reshape(-1)
    return {
        "width": float(w),
        "height": float(h),
        "aspect": float(max(w, h) / max(1, min(w, h))),
        "background_fraction": float(background.mean()),
        "foreground_luma_std": float(luma[fg].std()) if fg.any() else 0.0,
        "sharpness": float(lap_fg.var()),
        "foreground_mean_rgb": [float(v) for v in fg_pixels.mean(axis=0)],
    }


@dataclass
class QualityGate:
    ranges: dict[str, tuple[float, float]]
    color_mean: list[float]
    color_precision: list[list[float]]
    color_max_distance: float
    descriptions: dict[str, str] = field(default_factory=dict)

    def check(self, image: Image.Image) -> tuple[bool, list[str], dict]:
        f = image_features(image)
        reasons: list[str] = []
        labels = {
            "width": "image width", "height": "image height", "aspect": "shape (aspect ratio)",
            "background_fraction": "amount of empty background", "foreground_luma_std": "contrast",
            "sharpness": "sharpness",
        }
        for name in FEATURE_NAMES:
            lo, hi = self.ranges[name]
            v = float(f[name])  # type: ignore[arg-type]
            if v < lo:
                reasons.append(f"The {labels[name]} is lower than in the images the model was validated on.")
            elif v > hi:
                reasons.append(f"The {labels[name]} is higher than in the images the model was validated on.")
        diff = np.asarray(f["foreground_mean_rgb"]) - np.asarray(self.color_mean)
        dist = float(np.sqrt(diff @ np.asarray(self.color_precision) @ diff))
        f["color_distance"] = dist
        if dist > self.color_max_distance:
            reasons.append("The colours differ from the stained cell images the model was validated on "
                           "(different stain, lighting, camera, or not a blood-cell image).")
        return not reasons, reasons, f

    def to_dict(self) -> dict:
        return {"ranges": {k: list(v) for k, v in self.ranges.items()}, "color_mean": self.color_mean,
                "color_precision": self.color_precision, "color_max_distance": self.color_max_distance}

    @classmethod
    def from_dict(cls, d: dict) -> "QualityGate":
        return cls(ranges={k: (float(v[0]), float(v[1])) for k, v in d["ranges"].items()},
                   color_mean=list(d["color_mean"]), color_precision=[list(r) for r in d["color_precision"]],
                   color_max_distance=float(d["color_max_distance"]))


def fit_quality_gate(feature_rows: list[dict], lower_q: float = 0.005, upper_q: float = 0.995,
                     margin: float = 0.10) -> QualityGate:
    """Acceptable ranges = training-set quantiles widened by a margin. Fit on TRAINING images only."""
    ranges: dict[str, tuple[float, float]] = {}
    for name in FEATURE_NAMES:
        v = np.asarray([r[name] for r in feature_rows], dtype=np.float64)
        lo, hi = np.quantile(v, lower_q), np.quantile(v, upper_q)
        span = max(hi - lo, 1e-6)
        ranges[name] = (float(max(0.0, lo - margin * span)), float(hi + margin * span))
    rgb = np.asarray([r["foreground_mean_rgb"] for r in feature_rows], dtype=np.float64)
    mean = rgb.mean(axis=0)
    cov = np.cov(rgb - mean, rowvar=False) + np.eye(3) * 1e-3
    prec = np.linalg.inv(cov)
    d = np.sqrt(np.einsum("ij,jk,ik->i", rgb - mean, prec, rgb - mean))
    return QualityGate(ranges=ranges, color_mean=mean.tolist(), color_precision=prec.tolist(),
                       color_max_distance=float(np.quantile(d, upper_q) * (1 + margin)))
