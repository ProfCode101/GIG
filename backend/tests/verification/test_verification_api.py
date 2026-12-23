import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app
from app.modules.auth.dependencies import get_current_user
from app.modules.verification import api, service
from app.modules.verification.models import ConfirmedNid
from app.modules.verification.schema import FaceComparison


@pytest.fixture
def demo(monkeypatch):
    user = SimpleNamespace(
        id=uuid4(), email_verified_at=None, verification_status="not_submitted"
    )
    store = service.VerificationStore()
    monkeypatch.setattr(service, "verification_store", store)
    monkeypatch.setitem(app.dependency_overrides, api.verification_user, lambda: user)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: None)
    monkeypatch.setattr(service, "save_confirmed_nid", lambda db, user_id, data: None)
    # [rabeya] these tests cover the in-memory demo flow, not the admin review step
    monkeypatch.setenv("VERIFICATION_DEMO_AUTO_VERIFY", "1")
    monkeypatch.setattr(api.review, "submit_for_review", lambda db, user_id, submission_id: None)
    monkeypatch.setattr(service, "analyze_card", lambda image: ({
        "nid_number": "1234567890", "full_name": "Demo user",
        "date_of_birth": None, "ocr_text": "NID 1234567890",
    }, image))
    monkeypatch.setattr(service, "compare_faces", lambda portrait, selfie: FaceComparison(
        matched=portrait == selfie, score=1.0 if portrait == selfie else 0.0
    ))
    with TestClient(app) as client:
        yield client, user, store


def analyze(client, image=b"demo portrait", *, confirmed=True):
    response = client.post("/verification/analyze", files={"image": ("card.png", image)})
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    submission_id = response.json()["submission_id"]
    if confirmed:
        assert confirm_nid(client, submission_id).status_code == 200
    return submission_id


def confirm_nid(client, submission_id, **edits):
    return client.post("/verification/confirm_nid", json={
        "submission_id": str(submission_id),
        "full_name": "Corrected name",
        "date_of_birth": "1990-02-01",
        "nid_number": "০১২৩-৪৫৬৭৮৯",
        **edits,
    })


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


def test_completed_demo_requires_email_and_removes_portrait(demo):
    client, user, store = demo
    submission_id = analyze(client)
    portrait = Path(store._directory.name) / f"temp_{user.id}_nid.png"
    assert portrait.is_file()
    assert liveness(client, submission_id, 0).status_code == 409
    comparison = face(client, submission_id).json()
    assert comparison["matched"] and comparison["score"] == 1
    assert liveness(client, submission_id, comparison["face_revision"]).status_code == 200
    pending = client.get("/verification/status").json()
    assert not pending["email_verified"]
    assert not pending["demo_verified"]
    assert pending["status"] == "pending"
    assert pending["fail_reasons"] == []
    assert portrait.is_file()

    user.email_verified_at = datetime.now(timezone.utc)
    status = client.get("/verification/status").json()
    assert status["demo_verified"]
    assert status["status"] == "succeeded"
    assert status["fail_reasons"] == []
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
    status = client.get("/verification/status").json()
    assert status["liveliness_passed"] is None
    assert status["status"] == "failed"
    assert status["fail_reasons"] == ["face_mismatch"]
    assert face(client, uuid4()).status_code == 404


def test_new_card_invalidates_old_submission(demo):
    client, _, _ = demo
    first = analyze(client)
    second = analyze(client, b"second portrait")
    assert first != second
    assert face(client, first).status_code == 404
    assert face(client, second, b"second portrait").json()["matched"]


def test_invalid_card_is_reported_and_clears_on_a_new_attempt(demo, monkeypatch):
    client, user, store = demo
    first = analyze(client)
    user.email_verified_at = datetime.now(timezone.utc)

    def invalid_card(_image):
        raise service.InvalidDocument("NID number could not be found")

    with monkeypatch.context() as patch:
        patch.setattr(service, "analyze_card", invalid_card)
        response = client.post("/verification/analyze", files={"image": ("bad.png", b"bad card")})
        assert response.status_code == 422

    failed = client.get("/verification/status").json()
    assert failed["email_verified"] is True
    assert "phone_verified" not in failed
    assert failed["status"] == "failed"
    assert failed["nid_status"] == "invalid"
    assert failed["fail_reasons"] == ["invalid_nid"]
    assert not store._portrait(user.id).exists()
    assert face(client, first).status_code == 404

    new_submission = analyze(client)
    fresh = client.get("/verification/status").json()
    assert fresh["submission_id"] == new_submission
    assert fresh["status"] == "pending"
    assert fresh["fail_reasons"] == []


def test_failed_liveliness_and_verified_account_outcomes(demo):
    client, user, _ = demo
    submission_id = analyze(client)
    comparison = face(client, submission_id).json()
    assert liveness(client, submission_id, comparison["face_revision"], passed=False).status_code == 200

    failed = client.get("/verification/status").json()
    assert failed["status"] == "failed"
    assert failed["fail_reasons"] == ["liveliness_failed"]

    user.verification_status = "verified"
    succeeded = client.get("/verification/status").json()
    assert succeeded["status"] == "succeeded"
    assert succeeded["account_verified"] is True
    assert succeeded["fail_reasons"] == []


def test_confirmation_is_required_and_rejects_unknown_submissions(demo):
    client, _, _ = demo
    submission_id = analyze(client, confirmed=False)
    assert not client.get("/verification/status").json()["nid_confirmed"]
    assert face(client, submission_id).status_code == 409
    assert confirm_nid(client, uuid4()).status_code == 404
    assert confirm_nid(client, submission_id, date_of_birth="1900-02-30").status_code == 422
    assert confirm_nid(client, submission_id).json() == {"submission_id": submission_id}
    assert client.get("/verification/status").json()["nid_confirmed"]
    assert face(client, submission_id).json()["matched"]


def test_confirmation_upserts_encrypted_edits(pg_client, pg_db, monkeypatch):
    from secrets import randbelow
    from app.modules.users.models import User

    user = User(
        full_name="NID Confirmation Test",
        email=f"nid-test-{uuid4()}@example.test",
        mobile_e164=f"+88017{randbelow(10**8):08d}",
        status="active",
        email_verified_at=datetime.now(timezone.utc),
    )
    pg_db.add(user)
    pg_db.commit()
    user_id = user.id
    key = Fernet.generate_key()
    monkeypatch.setenv("NID_DATA_ENCRYPTION_KEY", key.decode())
    store = service.VerificationStore()
    monkeypatch.setattr(service, "verification_store", store)
    monkeypatch.setitem(app.dependency_overrides, api.verification_user, lambda: user)
    first = store.start(user_id, b"first portrait")
    assert confirm_nid(pg_client, first).status_code == 200
    second = store.start(user_id, b"replacement portrait")
    assert confirm_nid(pg_client, first).status_code == 404
    assert confirm_nid(pg_client, second, full_name="Updated name", father_name="Edited parent").status_code == 200

    saved = pg_db.get(ConfirmedNid, user_id)
    assert saved.submission_id == second
    assert b"Updated name" not in saved.details_encrypted
    assert json.loads(Fernet(key).decrypt(saved.details_encrypted)) == {
        "nid_number": "0123456789",
        "full_name": "Updated name",
        "date_of_birth": "1990-02-01",
        "mother_name": None,
        "father_name": "Edited parent",
    }


def test_demo_verified_worker_can_browse_and_apply(demo, monkeypatch):
    from app.modules.worker_tasks import service as worker_tasks

    client, user, _ = demo
    monkeypatch.setenv("VERIFICATION_DEMO_ENABLED", "1")
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: SimpleNamespace(get=lambda *_: user))
    monkeypatch.setattr(worker_tasks, "browse_tasks", lambda *_args, **kwargs: {
        "items": [], "total": 0, "limit": kwargs["limit"], "offset": kwargs["offset"],
    })

    assert client.get("/worker/tasks").status_code == 403
    submission_id = analyze(client)
    comparison = face(client, submission_id).json()
    assert liveness(client, submission_id, comparison["face_revision"]).status_code == 200
    assert client.get("/worker/tasks").status_code == 403

    user.email_verified_at = datetime.now(timezone.utc)
    assert client.get("/worker/tasks").status_code == 200
    # The verification dependency now lets the same demo result reach application handling.
    called = []
    from fastapi import HTTPException
    def reached_application(*args):
        called.append(True)
        raise HTTPException(404, "Task not found")
    monkeypatch.setattr(worker_tasks, "apply_to_task", reached_application)
    assert client.post(f"/worker/tasks/{uuid4()}/apply", json={"message": "I can help"}).status_code == 404
    assert called

    monkeypatch.setenv("VERIFICATION_DEMO_ENABLED", "0")
    assert client.get("/worker/tasks").status_code == 403
    user.verification_status = "verified"
    assert client.get("/worker/tasks").status_code == 200
