from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth.dependencies import get_current_user
from app.modules.verification import api, service
from app.modules.verification.schema import FaceComparison


@pytest.fixture
def demo(monkeypatch):
    user = SimpleNamespace(id=uuid4(), mobile_verified_at=None, verification_status="not_submitted")
    store = service.VerificationStore()
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setitem(app.dependency_overrides, api.verification_user, lambda: user)
    monkeypatch.setattr(service, "analyze_card", lambda image: ({
        "nid_number": "1234567890", "full_name": "Demo user",
        "date_of_birth": None, "ocr_text": "NID 1234567890",
    }, image))
    monkeypatch.setattr(service, "compare_faces", lambda portrait, selfie: FaceComparison(
        matched=portrait == selfie, score=1.0 if portrait == selfie else 0.0
    ))
    with TestClient(app) as client:
        yield client, user, store


def analyze(client, image=b"demo portrait"):
    response = client.post("/verification/analyze", files={"image": ("card.png", image)})
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    return response.json()["submission_id"]


def face(client, submission_id, image=b"demo portrait"):
    return client.post(
        "/verification/face_check",
        data={"submission_id": str(submission_id)},
        files={"photo": ("selfie.png", image)},
    )


def liveness(client, submission_id, revision, passed=True):
    return client.post("/verification/liveliness", json={
        "submission_id": submission_id, "face_revision": revision, "passed": passed,
    })


def test_demo_disabled_by_default(monkeypatch):
    monkeypatch.delenv("VERIFICATION_DEMO_ENABLED", raising=False)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: SimpleNamespace(id=uuid4()))
    with TestClient(app) as client:
        assert client.get("/verification/status").status_code == 404


def test_completed_demo_requires_phone_and_removes_portrait(demo):
    client, user, store = demo
    submission_id = analyze(client)
    portrait = Path(store._directory.name) / f"temp_{user.id}_nid.png"
    assert portrait.is_file()
    assert liveness(client, submission_id, 0).status_code == 409
    comparison = face(client, submission_id).json()
    assert comparison["matched"] and comparison["score"] == 1
    assert liveness(client, submission_id, comparison["face_revision"]).status_code == 200
    assert not client.get("/verification/status").json()["demo_verified"]
    assert portrait.is_file()

    user.mobile_verified_at = datetime.now(timezone.utc)
    status = client.get("/verification/status").json()
    assert status["demo_verified"]
    assert status["nid_status"] == "ocr_only"
    assert not status["account_verified"]
    assert not portrait.exists()
    assert client.get("/verification/status").json()["demo_verified"]


def test_face_retake_invalidates_previous_liveness(demo):
    client, _, _ = demo
    submission_id = analyze(client)
    first = face(client, submission_id).json()
    assert liveness(client, submission_id, first["face_revision"]).status_code == 200
    second = face(client, submission_id, b"different").json()
    assert not second["matched"]
    assert liveness(client, submission_id, first["face_revision"]).status_code == 409
    assert client.get("/verification/status").json()["liveliness_passed"] is None
    assert face(client, uuid4()).status_code == 404


def test_new_card_invalidates_old_submission(demo):
    client, _, _ = demo
    first = analyze(client)
    second = analyze(client, b"second portrait")
    assert first != second
    assert face(client, first).status_code == 404
    assert face(client, second, b"second portrait").json()["matched"]
