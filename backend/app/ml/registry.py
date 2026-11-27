"""Module catalogue and deployed-model registry."""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image

from .explain import overlay_png
from .model_card import ModelCard
from .predictors import Predictor, build_predictor
from .preprocessing import preprocess

log = logging.getLogger(__name__)

ModuleStage = Literal["live", "development"]
DeploymentState = Literal["deployed", "not_deployed", "error"]


@dataclass(frozen=True)
class ModuleSpec:
    key: str
    title: str
    modality: str
    description: str
    stage: ModuleStage
    planned_labels: tuple[str, ...]


MODULES: dict[str, ModuleSpec] = {
    "malaria": ModuleSpec(
        key="malaria",
        title="Malaria Detection",
        modality="Thin blood smear microscopy (single-cell crops)",
        description="Classifies segmented red blood cell images as parasitized or uninfected.",
        stage="live",
        planned_labels=("Uninfected", "Parasitized"),
    ),
    "fracture": ModuleSpec(
        key="fracture",
        title="Bone Fracture Detection",
        modality="Musculoskeletal X-ray",
        description="Fracture classification for bone radiographs.",
        stage="development",
        planned_labels=("Not fractured", "Fractured"),
    ),
    "brain-tumor": ModuleSpec(
        key="brain-tumor",
        title="Brain Tumor Classification",
        modality="Brain MRI",
        description="Tumour-type classification for brain MRI slices.",
        stage="development",
        planned_labels=("Glioma", "Meningioma", "Pituitary", "No tumour"),
    ),
}


@dataclass
class InferenceOutput:
    label: str
    confidence: float
    probabilities: dict[str, float]
    threshold: float | None
    processing_ms: int
    gradcam_png: bytes | None


@dataclass
class LoadedModel:
    spec: ModuleSpec
    state: DeploymentState
    card: ModelCard | None = None
    predictor: Predictor | None = None
    error: str | None = None
    loaded_at: float = field(default_factory=time.time)

    def run(self, image: Image.Image, want_gradcam: bool = True) -> InferenceOutput:
        if self.state != "deployed" or self.card is None or self.predictor is None:
            raise RuntimeError("Model is not deployed.")
        card = self.card
        started = time.perf_counter()
        batch = preprocess(image, card.preprocessing)
        probs = self.predictor.predict(batch)
        probabilities = {label: float(p) for label, p in zip(card.labels, probs)}
        threshold: float | None = None
        if card.output == "sigmoid_logit":
            positive = card.positive_label or card.labels[1]
            negative = next(label for label in card.labels if label != positive)
            threshold = card.decision_threshold
            label = positive if probabilities[positive] >= threshold else negative
        else:
            label = card.labels[int(np.argmax(probs))]
        confidence = probabilities[label]
        gradcam_png = None
        if want_gradcam and self.predictor.supports_gradcam:
            try:
                cam = self.predictor.gradcam(batch, card.labels.index(label))
                if cam is not None:
                    gradcam_png = overlay_png(image, cam)
            except Exception:  # explanation failure must never block a prediction
                log.exception("Grad-CAM failed for %s", card.name)
        return InferenceOutput(
            label=label,
            confidence=confidence,
            probabilities=probabilities,
            threshold=threshold,
            processing_ms=int((time.perf_counter() - started) * 1000),
            gradcam_png=gradcam_png,
        )


class ModelRegistry:
    def __init__(self, store_dir: Path) -> None:
        self.store_dir = store_dir
        self.models: dict[str, LoadedModel] = {}

    def load_all(self) -> None:
        for key, spec in MODULES.items():
            self.models[key] = self._load(spec)

    def _load(self, spec: ModuleSpec) -> LoadedModel:
        directory = self.store_dir / spec.key
        card_path = directory / "model_card.json"
        if not card_path.exists():
            return LoadedModel(spec=spec, state="not_deployed")
        try:
            card = ModelCard.model_validate(json.loads(card_path.read_text()))
            if card.module != spec.key:
                raise ValueError(f"model_card.module is '{card.module}', expected '{spec.key}'")
            weights = directory / card.weights_file
            if not weights.exists():
                raise FileNotFoundError(f"Weights file '{card.weights_file}' is missing")
            predictor = build_predictor(card, directory)
            log.info("Loaded %s %s for module %s", card.name, card.version, spec.key)
            return LoadedModel(spec=spec, state="deployed", card=card, predictor=predictor)
        except Exception as exc:  # surface any load problem through /api/models
            log.exception("Could not load model for %s", spec.key)
            return LoadedModel(spec=spec, state="error", error=f"{type(exc).__name__}: {exc}")

    def get(self, key: str) -> LoadedModel | None:
        return self.models.get(key)
