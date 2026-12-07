"""Framework adapters. Each turns a preprocessed batch into class probabilities.

Heavy frameworks (torch, onnxruntime) are imported lazily so the API can start
and report a clear status even before a model has been deployed.
"""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Protocol

import numpy as np

from .model_card import ModelCard


class Predictor(Protocol):
    supports_gradcam: bool

    def forward(self, batch: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        """Raw model output for a batch of one (logit(s), shape [k]) and, if available, the final feature map [C, h, w]."""

    def predict(self, batch: np.ndarray) -> np.ndarray:
        """Return uncalibrated probabilities with shape [len(card.labels)] for a batch of one."""

    def gradcam(self, batch: np.ndarray, class_index: int) -> np.ndarray | None:
        """Return a [H, W] activation map in [0, 1], or None if unsupported."""


def outputs_to_probabilities(raw: np.ndarray, card: ModelCard) -> np.ndarray:
    raw = np.asarray(raw, dtype=np.float64).reshape(-1)
    if card.output == "sigmoid_logit":
        if raw.size != 1:
            raise ValueError(f"Expected one logit for sigmoid output, got {raw.size}")
        p_positive = 1.0 / (1.0 + np.exp(-raw[0]))
        positive_index = card.labels.index(card.positive_label or card.labels[1])
        probs = np.zeros(2)
        probs[positive_index] = p_positive
        probs[1 - positive_index] = 1.0 - p_positive
        return probs
    if raw.size != len(card.labels):
        raise ValueError(f"Model returned {raw.size} outputs for {len(card.labels)} labels")
    if card.output == "softmax_logits":
        shifted = raw - raw.max()
        exp = np.exp(shifted)
        return exp / exp.sum()
    return raw / raw.sum()


class TorchPredictor:
    def __init__(self, card: ModelCard, directory: Path) -> None:
        import torch  # noqa: PLC0415

        self._torch = torch
        self._card = card
        weights = directory / card.weights_file
        if card.framework == "torchscript":
            self._model = torch.jit.load(str(weights), map_location="cpu")
            self.supports_gradcam = False
        else:
            module_path, _, class_name = (card.architecture or "").partition(":")
            module = importlib.import_module(f"app.ml.architectures.{module_path}")
            model_cls = getattr(module, class_name)
            self._model = model_cls(**card.architecture_kwargs)
            state = torch.load(str(weights), map_location="cpu", weights_only=True)
            if isinstance(state, dict) and "model_state_dict" in state:
                state = state["model_state_dict"]
            self._model.load_state_dict(state)
            self.supports_gradcam = card.gradcam is not None
        self._model.eval()
        torch.set_num_threads(max(1, min(4, torch.get_num_threads())))

    def forward(self, batch: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        with self._torch.inference_mode():
            raw = self._model(self._torch.from_numpy(batch)).cpu().numpy()
        return np.asarray(raw[0]).reshape(-1), None

    def predict(self, batch: np.ndarray) -> np.ndarray:
        return outputs_to_probabilities(self.forward(batch)[0], self._card)

    def gradcam(self, batch: np.ndarray, class_index: int) -> np.ndarray | None:
        if not self.supports_gradcam or self._card.gradcam is None:
            return None
        torch = self._torch
        layer = self._model
        for part in self._card.gradcam.target_layer.split("."):
            layer = layer[int(part)] if part.isdigit() else getattr(layer, part)

        store: dict[str, torch.Tensor] = {}
        forward = layer.register_forward_hook(lambda _m, _i, out: store.__setitem__("act", out))
        backward = layer.register_full_backward_hook(lambda _m, _gi, go: store.__setitem__("grad", go[0]))
        try:
            x = torch.from_numpy(batch).requires_grad_(True)
            self._model.zero_grad(set_to_none=True)
            out = self._model(x)
            if self._card.output == "sigmoid_logit":
                positive_index = self._card.labels.index(self._card.positive_label or self._card.labels[1])
                score = out.reshape(-1)[0] * (1.0 if class_index == positive_index else -1.0)
            else:
                score = out.reshape(-1)[class_index]
            score.backward()
            activations, gradients = store["act"][0], store["grad"][0]
            weights = gradients.mean(dim=(1, 2), keepdim=True)
            cam = torch.relu((weights * activations).sum(dim=0)).detach().cpu().numpy()
        finally:
            forward.remove()
            backward.remove()
        peak = float(cam.max())
        return cam / peak if peak > 0 else cam


class OnnxPredictor:
    """ONNX Runtime inference. If the graph also outputs the final feature map, the platform can compute
    the class activation map (card.cam) and the out-of-distribution distance (card.ood) without PyTorch."""

    supports_gradcam = False

    def __init__(self, card: ModelCard, directory: Path) -> None:
        import onnxruntime as ort  # noqa: PLC0415

        self._card = card
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self._session = ort.InferenceSession(str(directory / card.weights_file), options, providers=["CPUExecutionProvider"])
        self._input = self._session.get_inputs()[0].name
        names = [o.name for o in self._session.get_outputs()]
        wanted = card.onnx_outputs or {}
        self._logit_name = wanted.get("logit", names[0])
        self._feature_name = wanted.get("features") if wanted.get("features") in names else None

    def forward(self, batch: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        wanted = [self._logit_name] + ([self._feature_name] if self._feature_name else [])
        out = self._session.run(wanted, {self._input: batch})
        fmap = out[1][0] if self._feature_name else None
        return np.asarray(out[0][0]).reshape(-1), fmap

    def predict(self, batch: np.ndarray) -> np.ndarray:
        return outputs_to_probabilities(self.forward(batch)[0], self._card)

    def gradcam(self, batch: np.ndarray, class_index: int) -> np.ndarray | None:
        return None


def build_predictor(card: ModelCard, directory: Path) -> Predictor:
    if card.framework == "onnx":
        return OnnxPredictor(card, directory)
    return TorchPredictor(card, directory)
