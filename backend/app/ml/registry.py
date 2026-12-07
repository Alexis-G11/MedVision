"""Module catalogue and deployed-model registry."""
from __future__ import annotations

import hashlib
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
from .predictors import Predictor, build_predictor, outputs_to_probabilities
from .preprocessing import preprocess
from .quality import QualityGate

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


OutputStatus = Literal["result_available", "unable_to_assess"]


@dataclass
class InferenceOutput:
    """Typed inference result (safety blueprint section 4.1).

    `label` and `confidence` are None whenever status is "unable_to_assess"; `probabilities` and
    `raw_score` are still recorded for audit but must not be shown as a result.
    """

    status: OutputStatus
    label: str | None
    confidence: float | None
    probabilities: dict[str, float]
    threshold: float | None
    processing_ms: int
    gradcam_png: bytes | None
    reasons: list[str] = field(default_factory=list)
    score_kind: Literal["calibrated_probability", "model_score"] = "model_score"
    raw_score: float | None = None
    checks: dict = field(default_factory=dict)
    result_text: str | None = None


def _cam_from_features(fmap: np.ndarray, weights: list[float]) -> np.ndarray:
    w = np.asarray(weights, dtype=np.float32)
    cam = np.maximum((w[:, None, None] * fmap).sum(axis=0), 0.0)
    peak = float(cam.max())
    return cam / peak if peak > 0 else cam


@dataclass
class LoadedModel:
    spec: ModuleSpec
    state: DeploymentState
    card: ModelCard | None = None
    predictor: Predictor | None = None
    error: str | None = None
    loaded_at: float = field(default_factory=time.time)
    gate: QualityGate | None = None
    ood_stats: dict[str, np.ndarray] | None = None

    @property
    def supports_explanations(self) -> bool:
        return bool(self.predictor and (self.predictor.supports_gradcam or (self.card and self.card.cam)))

    def _unable(self, reasons: list[str], started: float, checks: dict, probabilities=None, raw=None, kind="model_score") -> InferenceOutput:
        card = self.card
        assert card is not None
        unable = card.wording.unable if card.wording else "Unable to assess this image."
        return InferenceOutput(
            status="unable_to_assess", label=None, confidence=None, probabilities=probabilities or {},
            threshold=card.decision_threshold if card.output == "sigmoid_logit" else None,
            processing_ms=int((time.perf_counter() - started) * 1000), gradcam_png=None, reasons=reasons,
            score_kind=kind, raw_score=raw, checks=checks, result_text=f"{unable} {' '.join(reasons)}".strip(),
        )

    def run(self, image: Image.Image, want_gradcam: bool = True) -> InferenceOutput:
        """Quality gate -> preprocessing -> model -> calibration -> out-of-distribution check -> abstention -> label."""
        if self.state != "deployed" or self.card is None or self.predictor is None:
            raise RuntimeError("Model is not deployed.")
        card = self.card
        started = time.perf_counter()
        checks: dict = {}

        # 1. Model-independent input checks. A failed gate means the model is never run.
        if self.gate is not None:
            ok, reasons, features = self.gate.check(image)
            checks["quality_gate"] = {"passed": ok, "features": features}
            if not ok:
                return self._unable(reasons, started, checks)

        # 2-3. Preprocess exactly as in training, then run the network.
        batch = preprocess(image, card.preprocessing)
        raw, fmap = self.predictor.forward(batch)
        raw_score = float(raw[0]) if raw.size == 1 else None

        # 4. Calibration (temperature scaling) turns the logit into a probability-like score.
        kind: Literal["calibrated_probability", "model_score"] = "model_score"
        scaled = raw
        if card.calibration is not None:
            scaled = raw / card.calibration.temperature
            kind = "calibrated_probability"
        probs = outputs_to_probabilities(scaled, card)
        probabilities = {label: float(p) for label, p in zip(card.labels, probs)}

        # 5. Out-of-distribution check in the network's own feature space.
        if self.ood_stats is not None and fmap is not None and card.ood is not None:
            pooled = fmap.mean(axis=(1, 2)).astype(np.float64)
            dists = [float(np.sqrt(max(0.0, (pooled - m) @ self.ood_stats["precision"] @ (pooled - m)))) for m in self.ood_stats["means"]]
            distance = float(min(dists))
            checks["ood"] = {"distance": distance, "max_distance": card.ood.max_distance}
            if distance > card.ood.max_distance:
                return self._unable(["The image is unlike the images the model was validated on."], started, checks,
                                    probabilities, raw_score, kind)

        # 6. Abstention band around the decision threshold.
        threshold: float | None = None
        if card.output == "sigmoid_logit":
            positive = card.positive_label or card.labels[1]
            negative = next(label for label in card.labels if label != positive)
            threshold = card.decision_threshold
            p_pos = probabilities[positive]
            if card.abstention is not None and card.abstention.low <= p_pos < card.abstention.high:
                checks["abstention"] = {"band": [card.abstention.low, card.abstention.high], "score": p_pos}
                return self._unable(["The model is not confident enough for this image (score too close to the decision threshold)."],
                                    started, checks, probabilities, raw_score, kind)
            label = positive if p_pos >= threshold else negative
        else:
            label = card.labels[int(np.argmax(probs))]

        # 7. Explanation map.
        gradcam_png = None
        if want_gradcam:
            try:
                cam = None
                if card.cam is not None and fmap is not None:
                    cam = _cam_from_features(fmap, card.cam.weights)
                elif self.predictor.supports_gradcam:
                    cam = self.predictor.gradcam(batch, card.labels.index(label))
                if cam is not None:
                    gradcam_png = overlay_png(image, cam)
            except Exception:  # an explanation failure must never block a prediction
                log.exception("Explanation map failed for %s", card.name)

        text = None
        if card.wording is not None:
            text = card.wording.positive if label == (card.positive_label or card.labels[1]) else card.wording.negative
        return InferenceOutput(
            status="result_available", label=label, confidence=probabilities[label], probabilities=probabilities,
            threshold=threshold, processing_ms=int((time.perf_counter() - started) * 1000), gradcam_png=gradcam_png,
            score_kind=kind, raw_score=raw_score, checks=checks, result_text=text,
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
            if card.weights_sha256:
                digest = hashlib.sha256(weights.read_bytes()).hexdigest()
                if digest != card.weights_sha256:
                    raise ValueError("Weights checksum does not match model_card.weights_sha256 (file changed or corrupted)")
            predictor = build_predictor(card, directory)
            gate = QualityGate.from_dict(card.quality_gate) if card.quality_gate else None
            ood_stats = None
            if card.ood is not None:
                with np.load(directory / card.ood.file) as npz:
                    ood_stats = {"means": npz["means"].astype(np.float64), "precision": npz["precision"].astype(np.float64)}
            log.info("Loaded %s %s for module %s", card.name, card.version, spec.key)
            return LoadedModel(spec=spec, state="deployed", card=card, predictor=predictor, gate=gate, ood_stats=ood_stats)
        except Exception as exc:  # surface any load problem through /api/models
            log.exception("Could not load model for %s", spec.key)
            return LoadedModel(spec=spec, state="error", error=f"{type(exc).__name__}: {exc}")

    def get(self, key: str) -> LoadedModel | None:
        return self.models.get(key)
