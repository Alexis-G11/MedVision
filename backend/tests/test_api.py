from __future__ import annotations

import json
import time
from pathlib import Path

import jwt
import numpy as np
import pytest
from fastapi import HTTPException
from PIL import Image

from app.auth import decode_token
from app.config import Settings
from app.ml.model_card import ModelCard, Preprocessing
from app.ml.predictors import outputs_to_probabilities
from app.ml.preprocessing import preprocess

from .conftest import CARD, OTHER, USER, png_bytes


def upload(client, module="malaria", data=None, content_type="image/png", notes=None):
    form = {"module": module}
    if notes:
        form["notes"] = notes
    return client.post("/api/analyses", data=form, files={"file": ("cell.png", data or png_bytes(), content_type)})


# --- Preprocessing & model card ------------------------------------------
def test_preprocess_shape_and_normalisation():
    image = Image.new("RGB", (142, 148), (210, 145, 153))
    config = Preprocessing(input_size=(128, 128), mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
    batch = preprocess(image, config)
    assert batch.shape == (1, 3, 128, 128)
    assert batch.dtype == np.float32
    expected = (np.array([210, 145, 153]) / 255 - 0.5) / 0.5
    assert np.allclose(batch[0, :, 0, 0], expected, atol=1e-5)


def test_preprocess_scaling_only_and_grayscale_conversion():
    batch = preprocess(Image.new("L", (40, 30), 255), Preprocessing(input_size=(32, 32)))
    assert batch.shape == (1, 3, 32, 32)
    assert np.allclose(batch, 1.0)


def test_card_validation():
    with pytest.raises(ValueError):
        ModelCard.model_validate({**CARD, "labels": ["a", "b", "c"]})
    with pytest.raises(ValueError):
        Preprocessing(input_size=(8, 8), mean=[0.1])
    assert ModelCard.model_validate(CARD).positive_label == "Parasitized"


def test_sigmoid_and_softmax_outputs():
    card = ModelCard.model_validate(CARD)
    probs = outputs_to_probabilities(np.array([0.0]), card)
    assert np.allclose(probs, [0.5, 0.5])
    soft = ModelCard.model_validate({**CARD, "labels": ["a", "b", "c"], "output": "softmax_logits"})
    out = outputs_to_probabilities(np.array([1.0, 2.0, 3.0]), soft)
    assert np.isclose(out.sum(), 1) and out.argmax() == 2


# --- Modules ---------------------------------------------------------------
def test_modules_report_stage_and_deployment(make_client, model_store):
    client = make_client(model_store)
    modules = {m["key"]: m for m in client.get("/api/modules").json()}
    assert modules["malaria"]["stage"] == "live"
    assert modules["malaria"]["deployment"]["state"] == "deployed"
    assert modules["malaria"]["model"]["testMetrics"] == {"accuracy": 0.9}
    assert modules["fracture"]["stage"] == "development"
    assert modules["brain-tumor"]["stage"] == "development"
    card = client.get("/api/modules/malaria/model-card").json()
    assert card["name"] == "TestNet"


def test_no_model_deployed_returns_503(make_client, tmp_path):
    client = make_client(tmp_path)
    modules = {m["key"]: m for m in client.get("/api/modules").json()}
    assert modules["malaria"]["deployment"]["state"] == "not_deployed"
    response = upload(client)
    assert response.status_code == 503
    assert "No Malaria Detection model" in response.json()["detail"]


def test_broken_card_is_reported(make_client, tmp_path):
    (tmp_path / "malaria").mkdir()
    (tmp_path / "malaria" / "model_card.json").write_text(json.dumps({**CARD, "weights_file": "missing.onnx"}))
    client = make_client(tmp_path)
    malaria = next(m for m in client.get("/api/modules").json() if m["key"] == "malaria")
    assert malaria["deployment"]["state"] == "error"
    assert "missing.onnx" in malaria["deployment"]["error"]


def test_development_modules_reject_uploads(make_client, model_store):
    client = make_client(model_store)
    assert upload(client, module="fracture").status_code == 409
    assert upload(client, module="nope").status_code == 404


# --- Analyses --------------------------------------------------------------
def test_full_analysis_lifecycle(make_client, model_store):
    client = make_client(model_store)
    response = upload(client, notes="slide 4")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["predictedLabel"] in ("Parasitized", "Uninfected")
    assert abs(sum(p["probability"] for p in body["probabilities"]) - 1) < 1e-6
    assert body["reference"].startswith("MV-")
    assert body["image"]["width"] == 120 and body["image"]["height"] == 100
    assert body["imageUrl"] and body["gradcamUrl"]
    assert body["threshold"] == 0.5
    assert body["notes"] == "slide 4"
    analysis_id = body["id"]

    page = client.get("/api/analyses").json()
    assert page["total"] == 1 and page["items"][0]["id"] == analysis_id
    assert client.get("/api/analyses", params={"q": body["reference"][-5:]}).json()["total"] == 1
    assert client.get("/api/analyses", params={"module": "fracture"}).json()["total"] == 0

    patched = client.patch(f"/api/analyses/{analysis_id}", json={"reviewStatus": "agree", "reviewerComment": "Ring forms visible"}).json()
    assert patched["reviewStatus"] == "agree"
    assert client.get("/api/analyses", params={"reviewStatus": "agree"}).json()["total"] == 1

    pdf = client.get(f"/api/analyses/{analysis_id}/report.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    csv_text = client.get("/api/analyses/export.csv").text
    assert body["reference"] in csv_text

    dash = client.get("/api/dashboard").json()
    assert dash["totalAnalyses"] == 1 and dash["byModule"] == {"malaria": 1}
    assert len(dash["daily"]) == 14 and dash["daily"][-1]["count"] == 1

    notes = client.get("/api/notifications").json()
    assert notes["unread"] == 1
    assert client.post("/api/notifications/read", json={}).status_code == 204
    assert client.get("/api/notifications").json()["unread"] == 0

    assert client.delete(f"/api/analyses/{analysis_id}").status_code == 204
    assert client.get(f"/api/analyses/{analysis_id}").status_code == 404
    assert make_client.storage.objects == {}
    actions = [e["action"] for e in make_client.db.tables["audit_events"]]
    assert "analysis.create" in actions and "analysis.delete" in actions


def test_users_cannot_see_each_others_analyses(make_client, model_store):
    client = make_client(model_store)
    analysis_id = upload(client).json()["id"]
    make_client.user = OTHER
    assert client.get(f"/api/analyses/{analysis_id}").status_code == 404
    assert client.delete(f"/api/analyses/{analysis_id}").status_code == 404
    assert client.get("/api/analyses").json()["total"] == 0


def test_upload_validation(make_client, model_store):
    client = make_client(model_store)
    assert upload(client, content_type="application/pdf").status_code == 415
    assert upload(client, data=b"not an image").status_code == 422
    assert upload(client, data=png_bytes(size=(4, 4))).status_code == 422


def test_preprocessing_from_card_is_applied(make_client, model_store):
    client = make_client(model_store)
    upload(client)
    loaded = client.app.state.registry.get("malaria")
    assert loaded.predictor.last_batch.shape == (1, 3, 64, 64)


# --- Profile ---------------------------------------------------------------
def test_profile_roundtrip(make_client, model_store):
    client = make_client(model_store)
    me = client.get("/api/me").json()
    assert me["email"] == USER.email and me["fullName"] == "Test Researcher"
    updated = client.patch("/api/me", json={"institution": "University of Rwanda", "preferences": {"viewerBackground": "light"}}).json()
    assert updated["institution"] == "University of Rwanda"
    assert updated["preferences"]["viewerBackground"] == "light"


# --- Assistant -------------------------------------------------------------
def test_assistant_conversation_with_analysis_context(make_client, model_store):
    client = make_client(model_store)
    analysis = upload(client).json()
    conversation = client.post("/api/assistant/conversations", json={"analysisId": analysis["id"]}).json()
    with client.stream("POST", f"/api/assistant/conversations/{conversation['id']}/messages", json={"content": "What does this result mean?"}) as r:
        events = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
    assert events[0]["type"] == "start"
    assert "".join(e["text"] for e in events if e["type"] == "delta") == "Model probability is not certainty."
    assert events[-1]["type"] == "done"
    system, messages = make_client.chat.calls[0]
    assert analysis["reference"] in system and "accuracy" in system
    assert messages == [{"role": "user", "content": "What does this result mean?"}]
    history = client.get(f"/api/assistant/conversations/{conversation['id']}/messages").json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    convs = client.get("/api/assistant/conversations").json()
    assert convs[0]["title"] == "What does this result mean?"
    assert client.delete(f"/api/assistant/conversations/{conversation['id']}").status_code == 204


def test_assistant_disabled_without_key(make_client, model_store):
    client = make_client(model_store, assistant=False)
    assert client.get("/api/assistant/status").json() == {"enabled": False, "model": None}
    conv = client.post("/api/assistant/conversations", json={}).json()
    assert client.post(f"/api/assistant/conversations/{conv['id']}/messages", json={"content": "hi"}).status_code == 503


# --- Auth ------------------------------------------------------------------
def test_hs256_token_verification():
    settings = Settings(supabase_url="https://abc.supabase.co", supabase_jwt_secret="x" * 40)
    claims = {"sub": USER.id, "aud": "authenticated", "iss": "https://abc.supabase.co/auth/v1", "exp": int(time.time()) + 60, "role": "authenticated"}
    assert decode_token(jwt.encode(claims, "x" * 40, algorithm="HS256"), settings)["sub"] == USER.id
    with pytest.raises(HTTPException) as exc:
        decode_token(jwt.encode({**claims, "exp": int(time.time()) - 120}, "x" * 40, algorithm="HS256"), settings)
    assert exc.value.status_code == 401
    with pytest.raises(HTTPException):
        decode_token(jwt.encode({**claims, "iss": "https://evil.example/auth/v1"}, "x" * 40, algorithm="HS256"), settings)


def test_unauthenticated_requests_are_rejected(model_store):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(Settings(model_store_dir=Path(model_store)), connect=False)) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/analyses").status_code == 401
