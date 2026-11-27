"""Render a Grad-CAM activation map as a colour overlay on the original image."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image

# Five-stop perceptual ramp (dark violet -> blue -> teal -> yellow), similar to viridis.
_STOPS = np.array(
    [[68, 1, 84], [59, 82, 139], [33, 145, 140], [94, 201, 98], [253, 231, 37]], dtype=np.float32
)


def colorize(cam: np.ndarray) -> np.ndarray:
    cam = np.clip(cam, 0.0, 1.0)
    position = cam * (len(_STOPS) - 1)
    low = np.floor(position).astype(int)
    high = np.minimum(low + 1, len(_STOPS) - 1)
    frac = (position - low)[..., None]
    return (_STOPS[low] * (1 - frac) + _STOPS[high] * frac).astype(np.uint8)


def overlay_png(original: Image.Image, cam: np.ndarray, alpha: float = 0.45) -> bytes:
    base = original.convert("RGB")
    cam_image = Image.fromarray((np.clip(cam, 0, 1) * 255).astype(np.uint8), mode="L")
    cam_resized = np.asarray(cam_image.resize(base.size, Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    heat = colorize(cam_resized).astype(np.float32)
    weight = (alpha * cam_resized)[..., None]
    blended = np.asarray(base, dtype=np.float32) * (1 - weight) + heat * weight
    buffer = io.BytesIO()
    Image.fromarray(blended.clip(0, 255).astype(np.uint8)).save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
