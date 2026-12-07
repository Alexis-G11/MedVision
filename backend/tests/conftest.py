from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.auth import CurrentUser, get_current_user
from app.config import Settings
from app.main import create_app
from app.ml import registry as registry_module
from app.services.database import InMemoryDatabase
from app.services.storage import InMemoryStorage

USER = CurrentUser(id="11111111-1111-1111-1111-111111111111", email="researcher@example.org", full_name="Test Researcher")
OTHER = CurrentUser(id="22222222-2222-2222-2222-222222222222", email="other@example.org")

CARD = {
    "module": "malaria",
    "name": "TestNet",
    "version": "0.1.0",
    "framework": "onnx",
    "weights_file": "model.onnx",
    "labels": ["Uninfected", "Parasitized"],
    "output": "sigmoid_logit",
    "decision_threshold": 0.5,
    "preprocessing": {"input_size": [64, 64], "mean": [0.5, 0.5, 0.5], "std": [0.25, 0.25, 0.25]},
    "evaluation": {"metrics": {"accuracy": 0.9}, "n_images": 4132},
    "limitations": ["Cell crops only."],
}


class FakePredictor:
    """Predicts 'Parasitized' when the red channel mean is above the image mean."""

    supports_gradcam = True

    def __init__(self, *_args) -> None:
        self.last_batch: np.ndarray | None = None

    def forward(self, batch: np.ndarray):
        self.last_batch = batch
        logit = float(batch[0, 0].mean() - batch[0].mean()) * 10
        return np.array([logit]), None

    def predict(self, batch: np.ndarray) -> np.ndarray:
        p = 1 / (1 + np.exp(-self.forward(batch)[0][0]))
        return np.array([1 - p, p])

    def gradcam(self, batch: np.ndarray, class_index: int) -> np.ndarray:
        return np.linspace(0, 1, 16 * 16).reshape(16, 16)


class FakeChat:
    model = "fake-model"

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[dict]]] = []

    async def stream(self, system: str, messages: list[dict]):
        self.calls.append((system, messages))
        for part in ("Model probability ", "is not ", "certainty."):
            yield part


def png_bytes(color=(200, 60, 120), size=(120, 100)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def model_store(tmp_path: Path) -> Path:
    directory = tmp_path / "malaria"
    directory.mkdir()
    (directory / "model_card.json").write_text(json.dumps(CARD))
    (directory / "model.onnx").write_bytes(b"fake")
    return tmp_path


@pytest.fixture
def make_client(monkeypatch):
    clients = []

    def factory(store: Path, user: CurrentUser = USER, assistant: bool = True):
        monkeypatch.setattr(registry_module, "build_predictor", lambda card, d: FakePredictor())
        app = create_app(Settings(model_store_dir=store, cors_origins=["http://localhost:5173"]), connect=False)
        app.dependency_overrides[get_current_user] = lambda: factory.user
        factory.user = user
        client = TestClient(app)
        client.__enter__()
        app.state.db = factory.db = getattr(factory, "db", None) or InMemoryDatabase()
        app.state.storage = factory.storage = getattr(factory, "storage", None) or InMemoryStorage()
        if assistant:
            app.state.assistant = factory.chat = FakeChat()
        clients.append(client)
        return client

    yield factory
    for c in clients:
        c.__exit__(None, None, None)
