"""Import the platform's own preprocessing and quality-gate code so training and inference share ONE implementation."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ml.model_card import Preprocessing  # noqa: E402
from app.ml.preprocessing import preprocess, to_color_mode  # noqa: E402
from app.ml.quality import QualityGate, fit_quality_gate, image_features  # noqa: E402

__all__ = ["Preprocessing", "preprocess", "to_color_mode", "QualityGate", "fit_quality_gate", "image_features", "BACKEND_DIR"]
