"""Exercises the real PyTorch path (state_dict + Grad-CAM). Skipped when torch is not installed."""
from __future__ import annotations

import json
import sys
import types

import pytest
from PIL import Image

torch = pytest.importorskip("torch")
nn = torch.nn

from app.ml.registry import MODULES, ModelRegistry  # noqa: E402

from .conftest import CARD  # noqa: E402


class TinyCNN(nn.Module):
    def __init__(self, width: int = 4) -> None:
        super().__init__()
        self.features = nn.Sequential(nn.Conv2d(3, width, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2), nn.Conv2d(width, width, 3, padding=1), nn.ReLU())
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(width, 1))

    def forward(self, x):
        return self.head(self.features(x))


def test_pytorch_state_dict_with_gradcam(tmp_path, monkeypatch):
    module = types.ModuleType("app.ml.architectures.tiny_test")
    module.TinyCNN = TinyCNN
    monkeypatch.setitem(sys.modules, "app.ml.architectures.tiny_test", module)

    directory = tmp_path / "malaria"
    directory.mkdir()
    torch.manual_seed(0)
    torch.save(TinyCNN(width=4).state_dict(), directory / "model.pt")
    card = {**CARD, "framework": "pytorch", "weights_file": "model.pt", "architecture": "tiny_test:TinyCNN",
            "architecture_kwargs": {"width": 4}, "gradcam": {"target_layer": "features.3"}}
    (directory / "model_card.json").write_text(json.dumps(card))

    registry = ModelRegistry(tmp_path)
    registry.load_all()
    loaded = registry.get("malaria")
    assert loaded.state == "deployed", loaded.error
    output = loaded.run(Image.new("RGB", (100, 90), (180, 90, 140)))
    assert output.label in MODULES["malaria"].planned_labels
    assert abs(sum(output.probabilities.values()) - 1) < 1e-6
    assert output.gradcam_png and output.gradcam_png.startswith(b"\x89PNG")
