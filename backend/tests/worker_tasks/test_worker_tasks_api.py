import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.core.security import create_access_token
from app.modules.auth import service as auth_service
from app.modules.catalog.models import Category
from app.modules.jobs.models import Job
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User


@pytest.fixture
def email_outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(settings, "BREVO_API_KEY", "test-key")
    monkeypatch.setattr(settings, "MAIL_FROM", "sender@example.com")
    monkeypatch.setattr(settings, "EMAIL_DEBUG_CONSOLE", False)
    monkeypatch.setattr(
        auth_service,
        "send_otp_email",
        lambda to, code, purpose, ttl_minutes=10: sent.append(
            {"to": to, "code": code, "purpose": purpose}
        ),
    )
    return sent


def _register_and_login(pg_client, email_outbox, role):
    suffix = secrets.token_hex(8)
    email = f"{role}-{suffix}@example.com"
    response = pg_client.post(
        "/auth/register",
        json={
            "full_name": f"Test {role.title()}",
            "email": email,
            "phone": f"017{secrets.randbelow(10**8):08d}",
            "password": "test-password-123",
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    account = response.json()
    assert account["roles"] == [role]
    assert account["status"] == "pending_verification"
    assert account["email_verified_at"] is None

    before_verification = pg_client.post(
        "/auth/login",
        json={"email": email, "password": "test-password-123"},
    )
    assert before_verification.status_code == 403

    sent_count = len(email_outbox)
    response = pg_client.post("/auth/email/send-otp", json={"email": email})
    assert response.status_code == 200, response.text
    code = email_outbox[sent_count]["code"]
    assert email_outbox[sent_count]["purpose"] == "verify_email"

    response = pg_client.post(
        "/auth/email/verify-otp",
        json={"email": email, "code": code},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "active"
    assert response.json()["email_verified_at"] is not None

    response = pg_client.post(
        "/auth/login",
        json={"email": email, "password": "test-password-123"},
    )
    assert response.status_code == 200, response.text
    return account, response.json()["access_token"]


@pytest.fixture
def worker_task(pg_db, monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "worker-task-test-signing-key")
    now = datetime.now(timezone.utc)
    suffix = secrets.token_hex(8)

    client = User(
        full_name="Task Client",
        email=f"client-{suffix}@example.com",
        mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
        email_verified_at=now,
        status="active",
    )
    worker = User(
        full_name="Task Worker",
        email=f"worker-{suffix}@example.com",
        mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
        email_verified_at=now,
        status="active",
        verification_status="verified",
        verified_at=now,
    )
    category = Category(
        slug=f"worker-task-{suffix}",
        name_en="Worker task",
        name_bn="Worker task",
    )
    pg_db.add_all([client, worker, category])
    pg_db.flush()
    pg_db.add_all([
        ClientProfile(user_id=client.id),
        GigWorkerProfile(user_id=worker.id),
    ])
    job = Job(
        client_user_id=client.id,
        category_id=category.id,
        title="Test worker task",
        description="A task for testing worker applications.",
        budget_poisha=50_000,
        duration_value=2,
        duration_unit="days",
        deadline_at=now + timedelta(days=2),
        hire_by_at=now + timedelta(days=9),
        unpaid_expires_at=now + timedelta(days=10),
        is_remote=True,
        status="funded",
    )
    pg_db.add(job)
    pg_db.commit()

    return {
        "job": job,
        "headers": {"Authorization": f"Bearer {create_access_token(worker.id)}"},
    }


def test_worker_can_browse_apply_list_and_withdraw(pg_client, worker_task):
    job = worker_task["job"]
    headers = worker_task["headers"]

    browse = pg_client.get("/worker/tasks", headers=headers)
    assert browse.status_code == 200, browse.text
    assert str(job.id) in {item["id"] for item in browse.json()["items"]}

    division_filtered = pg_client.get(
        "/worker/tasks",
        headers=headers,
        params={"division_id": 1},
    )
    assert division_filtered.status_code == 200, division_filtered.text
    assert str(job.id) not in {item["id"] for item in division_filtered.json()["items"]}

    detail = pg_client.get(f"/worker/tasks/{job.id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["my_application"] is None

    blocked_contact = pg_client.post(
        f"/worker/tasks/{job.id}/apply",
        headers=headers,
        json={"message": "Contact me at worker@example.com."},
    )
    assert blocked_contact.status_code == 422

    bid_request = pg_client.post(
        f"/worker/tasks/{job.id}/apply",
        headers=headers,
        json={"message": "I can complete this task.", "bid_taka": 400},
    )
    assert bid_request.status_code == 422

    applied = pg_client.post(
        f"/worker/tasks/{job.id}/apply",
        headers=headers,
        json={"message": "I can complete this task."},
    )
    assert applied.status_code == 201, applied.text
    application = applied.json()
    assert application["status"] == "pending"
    assert application["message"] == "I can complete this task."
    assert application["job_budget_taka"] == 500
    assert "bid_taka" not in application
    assert application["can_withdraw"] is True

    listed = pg_client.get("/worker/applications", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["application_id"] == application["application_id"]
    assert "bid_taka" not in listed.json()["items"][0]

    withdrawn = pg_client.post(
        f"/worker/applications/{application['application_id']}/withdraw",
        headers=headers,
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["can_withdraw"] is False

    repeated = pg_client.post(
        f"/worker/applications/{application['application_id']}/withdraw",
        headers=headers,
    )
    assert repeated.status_code == 409


def test_client_and_worker_signup_email_verification_and_task_flow(
    pg_client, pg_db, email_outbox, monkeypatch
):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "worker-task-test-signing-key")
    client, client_token = _register_and_login(pg_client, email_outbox, "client")
    worker, worker_token = _register_and_login(pg_client, email_outbox, "worker")

    worker_user = pg_db.get(User, UUID(worker["id"]))
    worker_user.verification_status = "verified"
    worker_user.verified_at = datetime.now(timezone.utc)

    suffix = secrets.token_hex(8)
    category = Category(
        slug=f"registered-worker-{suffix}",
        name_en="Registered worker task",
        name_bn="Registered worker task",
    )
    pg_db.add(category)
    pg_db.flush()
    now = datetime.now(timezone.utc)
    job = Job(
        client_user_id=UUID(client["id"]),
        category_id=category.id,
        title="Task from registered client",
        description="A funded task for the registered worker.",
        budget_poisha=50_000,
        duration_value=2,
        duration_unit="days",
        deadline_at=now + timedelta(days=2),
        hire_by_at=now + timedelta(days=9),
        unpaid_expires_at=now + timedelta(days=10),
        is_remote=True,
        status="funded",
    )
    pg_db.add(job)
    pg_db.commit()

    worker_headers = {"Authorization": f"Bearer {worker_token}"}
    browse = pg_client.get("/worker/tasks", headers=worker_headers)
    assert browse.status_code == 200, browse.text
    assert str(job.id) in {item["id"] for item in browse.json()["items"]}

    detail = pg_client.get(f"/worker/tasks/{job.id}", headers=worker_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["my_application"] is None

    applied = pg_client.post(
        f"/worker/tasks/{job.id}/apply",
        headers=worker_headers,
        json={"message": "I can complete this task."},
    )
    assert applied.status_code == 201, applied.text
    application = applied.json()
    assert application["status"] == "pending"
    assert application["can_withdraw"] is True

    applications = pg_client.get("/worker/applications", headers=worker_headers)
    assert applications.status_code == 200, applications.text
    assert applications.json()["items"][0]["application_id"] == application["application_id"]

    withdrawn = pg_client.post(
        f"/worker/applications/{application['application_id']}/withdraw",
        headers=worker_headers,
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["can_withdraw"] is False


def test_demo_verification_unlocks_all_offer_operations(pg_client, pg_db, worker_task, monkeypatch):
    from app.modules.verification import service as verification
    from app.core.security import decode_access_token
    worker_id = decode_access_token(worker_task['headers']['Authorization'].split()[1])[0]
    worker = pg_db.get(User, worker_id)
    worker.verification_status, worker.verified_at = 'not_submitted', None
    pg_db.commit()
    monkeypatch.setenv('VERIFICATION_DEMO_ENABLED', '1')
    monkeypatch.setattr(verification.verification_store, 'is_demo_verified', lambda uid, *, email_verified: uid == worker.id and email_verified)
    headers, job = worker_task['headers'], worker_task['job']
    assert pg_client.get('/worker/tasks', headers=headers).status_code == 200
    applied = pg_client.post(f'/worker/tasks/{job.id}/apply', headers=headers, json={'message': 'Demo verified worker offer'})
    assert applied.status_code == 201, applied.text
    application_id = applied.json()['application_id']
    assert pg_client.get('/worker/applications', headers=headers).status_code == 200
    assert pg_client.get(f'/worker/applications/{application_id}', headers=headers).status_code == 200
    assert pg_client.post(f'/worker/applications/{application_id}/withdraw', headers=headers).status_code == 200
    pg_db.refresh(worker)
    assert worker.verification_status == 'not_submitted' and worker.verified_at is None
    monkeypatch.setenv('VERIFICATION_DEMO_ENABLED', '0')
    assert pg_client.get('/worker/applications', headers=headers).status_code == 403


def test_database_rejects_unverified_actor_without_demo_marker(pg_db, worker_task):
    from sqlalchemy.exc import DBAPIError
    from app.core.security import decode_access_token
    worker_id = decode_access_token(worker_task['headers']['Authorization'].split()[1])[0]
    worker = pg_db.get(User, worker_id)
    worker.verification_status, worker.verified_at = 'not_submitted', None
    pg_db.commit()
    with pg_db.begin_nested():
        pg_db.execute(text("SELECT set_config('app.demo_verified_user_id', '', true)"))
        with pytest.raises(DBAPIError, match='GIG_VERIFICATION_REQUIRED'):
            with pg_db.begin_nested():
                pg_db.execute(text("SELECT gig.require_user_ready(:uid, 'worker')"), {'uid': worker.id})
