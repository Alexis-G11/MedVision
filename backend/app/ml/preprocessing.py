"""Image preprocessing driven entirely by the model card.

Pipeline (matches the notebook lessons):
  load -> verify/convert colour mode -> resize -> float32 / scale
  -> optional channel-wise (x - mean) / std -> HWC to CHW -> add batch axis
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .model_card import Preprocessing

_RESAMPLE = {
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
    "nearest": Image.Resampling.NEAREST,
    "lanczos": Image.Resampling.LANCZOS,
}

# Guard against decompression bombs from untrusted uploads.
Image.MAX_IMAGE_PIXELS = 60_000_000


class InvalidImage(ValueError):
    pass


@dataclass
class DecodedImage:
    image: Image.Image
    width: int
    height: int
    original_mode: str
    format: str | None


def decode_image(data: bytes) -> DecodedImage:
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise InvalidImage("The file is not a readable image.") from exc
    fmt = image.format
    original_mode = image.mode
    image = ImageOps.exif_transpose(image) or image
    if image.width < 8 or image.height < 8:
        raise InvalidImage("The image is too small to analyse (minimum 8 × 8 pixels).")
    return DecodedImage(image=image, width=image.width, height=image.height, original_mode=original_mode, format=fmt)


def to_color_mode(image: Image.Image, mode: str) -> Image.Image:
    if image.mode == mode:
        return image
    if image.mode in ("RGBA", "LA", "P") and mode == "RGB":
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (0, 0, 0))
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return image.convert(mode)


def preprocess(image: Image.Image, config: Preprocessing) -> np.ndarray:
    """Return a float32 batch of shape [1, C, H, W]."""
    image = to_color_mode(image, config.color_mode)
    height, width = config.input_size
    resized = image.resize((width, height), _RESAMPLE[config.interpolation])
    array = np.asarray(resized, dtype=np.float32) / np.float32(config.scale)
    if array.ndim == 2:
        array = array[:, :, None]
    if config.mean is not None:
        array = array - np.asarray(config.mean, dtype=np.float32)
    if config.std is not None:
        array = array / np.asarray(config.std, dtype=np.float32)
    chw = np.transpose(array, (2, 0, 1))
    return np.ascontiguousarray(chw[None, ...], dtype=np.float32)
