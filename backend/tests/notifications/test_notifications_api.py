"""Notification center: the bell feed, email preferences and the email sender (real PostgreSQL)."""

import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import text

from app.core.config import settings
from app.core.security import hash_password
from app.integrations.email_client import EmailSendError
from app.modules.auth import service as auth_service
from app.modules.notifications import delivery
from app.modules.notifications.service import notify
from app.modules.payments import escrow
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User
from tests.payments.test_escrow import funded  # noqa: F401  (reuse the funded-job fixture)

PASSWORD = "current-pass-123"


def _token(user_id) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now - timedelta(seconds=30), "exp": now + timedelta(hours=1)}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


@pytest.fixture
def make_user(pg_db):
    def make(role="worker") -> tuple[User, dict]:
        user = User(
            full_name="Notify Tester",
            email=f"notify-{secrets.token_hex(6)}@example.com",
            mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
            email_verified_at=datetime.now(timezone.utc) - timedelta(days=2),
            password_hash=hash_password(PASSWORD),
            password_updated_at=datetime.now(timezone.utc) - timedelta(days=2),
            status="active",
        )
        pg_db.add(user)
        pg_db.flush()
        pg_db.add(ClientProfile(user_id=user.id) if role == "client" else GigWorkerProfile(user_id=user.id))
        pg_db.commit()
        return user, {"Authorization": f"Bearer {_token(user.id)}"}

    return make


@pytest.fixture
def same_session(pg_db):
    """A session factory for delivery.send_pending that reuses the test's rolled-back session."""

    @contextmanager
    def factory():
        yield pg_db

    return factory


@pytest.fixture
def outbox(monkeypatch):
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(delivery, "send_email", lambda to, subject, body, page: sent.append((to, subject)))
    return sent


def _deliveries(db, user_id) -> list[tuple[str, str, str]]:
    return [
        tuple(row)
        for row in db.execute(
            text(
                """select n.type_code, d.channel, d.status from gig.notification_deliveries d
                   join gig.notifications n on n.id = d.notification_id
                   where n.user_id = :uid order by n.type_code, d.channel"""
            ),
            {"uid": user_id},
        ).all()
    ]


# ---------- the bell feed ----------


def test_feed_unread_count_and_mark_read(pg_client, pg_db, make_user):
    user, headers = make_user()
    notify(pg_db, user.id, "hired", dedupe=f"t:hired:{user.id}")
    notify(pg_db, user.id, "proposal_rejected", dedupe=f"t:rejected:{user.id}")
    pg_db.commit()

    feed = pg_client.get("/notifications", headers=headers).json()
    assert feed["total"] == 2 and feed["unread_count"] == 2
    assert {item["title"] for item in feed["items"]} == {"You were accepted", "Application not selected"}
    assert pg_client.get("/notifications/unread-count", headers=headers).json() == {"unread_count": 2}

    first = feed["items"][0]["id"]
    assert pg_client.post(f"/notifications/{first}/read", headers=headers).json() == {"unread_count": 1}
    unread = pg_client.get("/notifications", params={"unread_only": True}, headers=headers).json()
    assert [item["id"] for item in unread["items"]] != [first] and unread["total"] == 1

    assert pg_client.post("/notifications/read-all", headers=headers).json() == {"unread_count": 0}


def test_cannot_read_someone_elses_notification(pg_client, pg_db, make_user):
    owner, _ = make_user()
    _, stranger = make_user()
    notify(pg_db, owner.id, "hired", dedupe=f"t:owner:{owner.id}")
    pg_db.commit()
    notification_id = pg_db.scalar(text("select id from gig.notifications where user_id = :u"), {"u": owner.id})

    assert pg_client.post(f"/notifications/{notification_id}/read", headers=stranger).status_code == 404
    assert pg_client.get("/notifications", headers=stranger).json()["total"] == 0


def test_repeated_dedupe_key_adds_one_notification(pg_db, make_user):
    user, _ = make_user()
    for _ in range(2):
        notify(pg_db, user.id, "hired", dedupe=f"t:once:{user.id}")
    assert pg_db.scalar(text("select count(*) from gig.notifications where user_id = :u"), {"u": user.id}) == 1


# ---------- email preferences ----------


def test_preferences_show_defaults_and_lock_mandatory_types(pg_client, make_user):
    _, headers = make_user()
    items = {item["type"]: item for item in pg_client.get("/notifications/preferences", headers=headers).json()["items"]}

    assert items["hired"]["mandatory"] is True and items["hired"]["email_enabled"] is True
    assert items["proposal_received"]["mandatory"] is False and items["proposal_received"]["email_enabled"] is False
    assert items["proposal_received"]["title"] == "New application"


def test_turning_email_on_queues_email_for_that_type(pg_client, pg_db, make_user):
    user, headers = make_user(role="client")
    notify(pg_db, user.id, "proposal_received", dedupe=f"t:before:{user.id}")
    pg_db.commit()
    assert _deliveries(pg_db, user.id) == []  # email is off by default for new applications

    reply = pg_client.put(
        "/notifications/preferences",
        json={"items": [{"type": "proposal_received", "email_enabled": True}]},
        headers=headers,
    )
    assert reply.status_code == 200
    assert {i["type"]: i["email_enabled"] for i in reply.json()["items"]}["proposal_received"] is True

    notify(pg_db, user.id, "proposal_received", dedupe=f"t:after:{user.id}")
    pg_db.commit()
    assert _deliveries(pg_db, user.id) == [("proposal_received", "email", "pending")]


def test_turning_email_off_stops_emails(pg_client, pg_db, make_user):
    user, headers = make_user()
    pg_client.put(
        "/notifications/preferences",
        json={"items": [{"type": "review_reminder", "email_enabled": False}]},
        headers=headers,
    )
    notify(pg_db, user.id, "review_reminder", dedupe=f"t:off:{user.id}")
    pg_db.commit()
    assert _deliveries(pg_db, user.id) == []


def test_mandatory_and_unknown_types_are_refused(pg_client, make_user):
    _, headers = make_user()
    locked = pg_client.put(
        "/notifications/preferences", json={"items": [{"type": "hired", "email_enabled": False}]}, headers=headers
    )
    assert locked.status_code == 400 and "cannot be turned off" in locked.json()["detail"]

    unknown = pg_client.put(
        "/notifications/preferences", json={"items": [{"type": "nope", "email_enabled": True}]}, headers=headers
    )
    assert unknown.status_code == 422


def test_notification_endpoints_need_login(pg_client):
    for method, path in (("get", "/notifications"), ("get", "/notifications/preferences"),
                         ("get", "/notifications/unread-count"), ("post", "/notifications/read-all")):
        assert getattr(pg_client, method)(path).status_code == 401


# ---------- the email sender ----------


def test_sender_emails_pending_rows_and_skips_sms(pg_db, make_user, same_session, outbox):
    user, _ = make_user()
    notify(pg_db, user.id, "hired", dedupe=f"t:send:{user.id}")  # hired: email and SMS by default
    pg_db.commit()

    delivery.send_pending(same_session)

    assert (user.email, "GIG: You were accepted") in outbox
    assert _deliveries(pg_db, user.id) == [("hired", "email", "sent"), ("hired", "sms", "skipped")]


def test_sender_skips_old_notifications(pg_db, make_user, same_session, outbox):
    user, _ = make_user()
    notify(pg_db, user.id, "hired", dedupe=f"t:old:{user.id}")
    pg_db.execute(text("update gig.notifications set created_at = now() - interval '2 days' where user_id = :u"),
                  {"u": user.id})
    pg_db.commit()

    delivery.send_pending(same_session)

    assert all(to != user.email for to, _ in outbox)
    assert ("hired", "email", "skipped") in _deliveries(pg_db, user.id)


def test_sender_retries_then_gives_up(pg_db, make_user, same_session, monkeypatch):
    user, _ = make_user()

    def fail(*_args):
        raise EmailSendError("Email provider returned 500")

    monkeypatch.setattr(delivery, "send_email", fail)
    notify(pg_db, user.id, "hired", dedupe=f"t:fail:{user.id}")
    pg_db.commit()

    for expected in ("pending", "pending", "failed"):
        delivery.send_pending(same_session)
        assert ("hired", "email", expected) in _deliveries(pg_db, user.id)


def test_build_email_links_to_the_notifications_page():
    subject, body, page = delivery.build_email("payment_released", "Fix my sink", "Rahim")
    assert subject == "GIG: Payment released"
    assert 'The payment for "Fix my sink" has been released.' in body
    assert f"{settings.FRONTEND_URL}/notifications" in body and "Rahim" in page


# ---------- events that create notifications ----------


def test_password_change_notifies_in_bell_without_a_second_email(pg_client, pg_db, make_user, monkeypatch):
    monkeypatch.setattr(auth_service, "send_notice_email", lambda *args: None)
    user, headers = make_user()

    reply = pg_client.post(
        "/auth/password/change",
        json={"current_password": PASSWORD, "new_password": "brand-new-pass-456"},
        headers=headers,
    )
    assert reply.status_code == 200

    new_headers = {"Authorization": f"Bearer {reply.json()['access_token']}"}
    titles = [item["title"] for item in pg_client.get("/notifications", headers=new_headers).json()["items"]]
    assert titles == ["Password changed"]
    # The password-change email is sent by auth itself, so the queued copy is skipped.
    assert ("password_changed", "email", "skipped") in _deliveries(pg_db, user.id)


# ---------- the job lifecycle fills both people's bells ----------


def _types(db, user_id) -> list[str]:
    return list(db.scalars(text("select type_code from gig.notifications where user_id = :u order by created_at, type_code"),
                           {"u": user_id}))


def test_job_lifecycle_notifies_client_and_worker(funded):
    db, client, worker, _, job, proposal = funded
    escrow.hire(db, client.id, job.id, proposal.id)
    escrow.start(db, worker.id, job.id)
    escrow.complete(db, worker.id, job.id, "Finished the requested work")
    escrow.approve(db, client.id, job.id)
    escrow.payout(db, worker.id, job.id)
    escrow.approve(db, client.id, job.id)  # a repeated click adds nothing

    assert set(_types(db, client.id)) == {"job_funded", "marked_in_progress", "delivery_submitted"}
    assert set(_types(db, worker.id)) == {"payment_released", "payout_sent"}
    assert len(_types(db, worker.id)) == 2


def test_cancelling_notifies_client_refund_and_hired_worker(funded):
    db, client, worker, _, job, proposal = funded
    escrow.hire(db, client.id, job.id, proposal.id)
    escrow.cancel(db, client.id, job.id)

    assert "refund_sent" in _types(db, client.id)
    assert _types(db, worker.id) == ["job_cancelled"]
