"""Model card: the contract between your training notebooks and the platform.

Every deployed model lives in ``model_store/<module>/`` with a
``model_card.json`` and a weights file. The card records every preprocessing
decision you make during model development, so inference reproduces training
exactly. Nothing about preprocessing is hard-coded in the API.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Preprocessing(BaseModel):
    input_size: tuple[int, int] = Field(description="(height, width) fed to the network")
    interpolation: Literal["bilinear", "bicubic", "nearest", "lanczos"] = "bilinear"
    color_mode: Literal["RGB", "L"] = "RGB"
    scale: float = Field(255.0, description="Pixel values are divided by this first (255 maps uint8 to [0, 1]).")
    mean: list[float] | None = Field(None, description="Per-channel mean subtracted after scaling. Omit for none.")
    std: list[float] | None = Field(None, description="Per-channel std divided after subtracting the mean.")

    @model_validator(mode="after")
    def _check_channels(self) -> "Preprocessing":
        channels = 3 if self.color_mode == "RGB" else 1
        for name, values in (("mean", self.mean), ("std", self.std)):
            if values is not None and len(values) != channels:
                raise ValueError(f"preprocessing.{name} needs {channels} values for color_mode {self.color_mode}")
        if self.std is not None and any(v <= 0 for v in self.std):
            raise ValueError("preprocessing.std values must be positive")
        return self


class ConfusionMatrix(BaseModel):
    labels: list[str]
    matrix: list[list[int]]


class HistoryPoint(BaseModel):
    epoch: int
    train_loss: float | None = None
    val_loss: float | None = None
    train_accuracy: float | None = None
    val_accuracy: float | None = None


class Evaluation(BaseModel):
    """Final, held-out test-set evaluation. Only fill this in after tuning is frozen."""

    split: str = "test"
    evaluated_at: str | None = None
    n_images: int | None = None
    n_patients: int | None = None
    metrics: dict[str, float] = Field(default_factory=dict)
    confusion_matrix: ConfusionMatrix | None = None
    notes: str | None = None


class DatasetInfo(BaseModel):
    name: str | None = None
    description: str | None = None
    train_images: int | None = None
    val_images: int | None = None
    test_images: int | None = None
    train_patients: int | None = None
    val_patients: int | None = None
    test_patients: int | None = None
    split_strategy: str | None = None


class GradCamConfig(BaseModel):
    target_layer: str = Field(description="Dotted attribute path to the conv layer, e.g. 'features.6'")


class Calibration(BaseModel):
    method: Literal["temperature_scaling"] = "temperature_scaling"
    temperature: float = Field(gt=0)
    fitted_on: str | None = None


class Abstention(BaseModel):
    """Calibrated positive-class probabilities in [low, high) return "unable to assess"."""

    low: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)
    validation_rate: float | None = None


class OodConfig(BaseModel):
    file: str
    max_distance: float = Field(gt=0)
    method: str | None = None


class CamConfig(BaseModel):
    """Linear-head weights over the final feature map: CAM = ReLU(sum_k w_k A_k) (exact Grad-CAM for GAP + linear)."""

    weights: list[float]
    bias: float = 0.0


class Wording(BaseModel):
    object_assessed: str = "image"
    positive: str
    negative: str
    unable: str = "Unable to assess this image."


class ModelCard(BaseModel):
    module: str
    name: str
    version: str
    task: str = "image_classification"
    framework: Literal["pytorch", "torchscript", "onnx"]
    weights_file: str
    weights_sha256: str | None = None
    onnx_outputs: dict[str, str] | None = Field(None, description="ONNX output names, e.g. {'logit': 'logit', 'features': 'features'}")
    architecture: str | None = Field(
        None, description="For framework=pytorch: 'module.path:ClassName' importable from app.ml.architectures"
    )
    architecture_kwargs: dict = Field(default_factory=dict)
    labels: list[str] = Field(min_length=2)
    positive_label: str | None = None
    output: Literal["sigmoid_logit", "softmax_logits", "probabilities"] = "sigmoid_logit"
    decision_threshold: float = Field(0.5, ge=0.0, le=1.0)
    preprocessing: Preprocessing
    preprocessing_version: str | None = None
    threshold_version: str | None = None
    calibration: Calibration | None = None
    abstention: Abstention | None = None
    ood: OodConfig | None = None
    quality_gate: dict | None = None
    cam: CamConfig | None = None
    wording: Wording | None = None
    gradcam: GradCamConfig | None = None
    dataset: DatasetInfo = Field(default_factory=DatasetInfo)
    training: dict = Field(default_factory=dict)
    training_history: list[HistoryPoint] = Field(default_factory=list)
    validation_metrics: dict[str, float] = Field(default_factory=dict)
    evaluation: Evaluation | None = None
    intended_use: str | None = None
    limitations: list[str] = Field(default_factory=list)
    released_at: str | None = None

    @model_validator(mode="after")
    def _check(self) -> "ModelCard":
        if self.output == "sigmoid_logit":
            if len(self.labels) != 2:
                raise ValueError("output 'sigmoid_logit' requires exactly two labels [negative, positive]")
            if self.positive_label is None:
                self.positive_label = self.labels[1]
            if self.positive_label not in self.labels:
                raise ValueError("positive_label must be one of labels")
        if self.framework == "pytorch" and not self.architecture:
            raise ValueError("framework 'pytorch' requires 'architecture'")
        if self.abstention and not self.abstention.low <= self.decision_threshold <= self.abstention.high:
            raise ValueError("abstention band must contain decision_threshold")
        return self
