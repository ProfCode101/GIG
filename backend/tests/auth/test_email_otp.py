"""Email verification and password reset by email (real PostgreSQL, Brevo mocked out)."""

import secrets
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text, update

from app.core.config import settings
from app.core.security import hash_password
from app.modules.auth import service
from app.modules.auth.models import EmailOtp, PasswordResetToken
from app.modules.users.models import User

PASSWORD = "old-password-123"
NEW_PASSWORD = "brand-new-password-456"


@pytest.fixture(autouse=True)
def needs_migration_0005(pg_db):
    if not pg_db.scalar(text("select 1 from gig.platform_settings where key = 'email_otp_ttl_seconds'")):
        pytest.fail("Database is missing migration 0005. Run: alembic upgrade head")


@pytest.fixture
def outbox(monkeypatch):
    """Capture emails instead of calling Brevo."""
    sent: list[dict] = []
    monkeypatch.setattr(settings, "BREVO_API_KEY", "test-key")
    monkeypatch.setattr(settings, "MAIL_FROM", "sender@example.com")
    monkeypatch.setattr(settings, "EMAIL_DEBUG_CONSOLE", False)
    monkeypatch.setattr(
        service,
        "send_otp_email",
        lambda to, otp, purpose, ttl_minutes=10: sent.append({"to": to, "code": otp, "purpose": purpose}),
    )
    monkeypatch.setattr(
        service, "send_notice_email", lambda to, subject, text: sent.append({"to": to, "subject": subject})
    )
    return sent


def _random_phone() -> str:
    return f"+88017{secrets.randbelow(10**8):08d}"


@pytest.fixture
def make_user(pg_db):
    def make(**overrides) -> User:
        values = dict(
            full_name="Email Tester",
            email=f"email-{secrets.token_hex(6)}@example.com",
            mobile_e164=_random_phone(),
            password_hash=hash_password(PASSWORD),
            password_updated_at=datetime.now(timezone.utc) - timedelta(days=1),
            status="pending_verification",
        )
        values.update(overrides)
        user = User(**values)
        pg_db.add(user)
        pg_db.commit()
        return user

    return make


@pytest.fixture
def new_user(make_user):
    """Just signed up: email not verified, cannot log in yet."""
    return make_user()


@pytest.fixture
def active_user(make_user):
    return make_user(status="active", email_verified_at=datetime.now(timezone.utc) - timedelta(days=1))


def _send(client, email):
    return client.post("/auth/email/send-otp", json={"email": email})


def _verify(client, email, code):
    return client.post("/auth/email/verify-otp", json={"email": email, "code": code})


def _forgot(client, email):
    return client.post("/auth/password/email/forgot", json={"email": email})


def _verify_reset(client, email, code):
    return client.post("/auth/password/email/verify-otp", json={"email": email, "code": code})


def _login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def _wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def _expire_open_code(db, email, purpose):
    now = db.scalar(select(func.now()))
    db.execute(
        update(EmailOtp)
        .where(EmailOtp.email == email, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
        .values(created_at=now - timedelta(minutes=20), expires_at=now - timedelta(minutes=10))
    )
    db.commit()


# ---------- email verification ----------


def test_verify_email_flow_activates_account(pg_client, pg_db, outbox, new_user):
    assert _login(pg_client, new_user.email, PASSWORD).status_code == 403

    response = _send(pg_client, new_user.email)
    assert response.status_code == 200, response.text
    assert response.json()["expires_in"] == 600
    assert response.json()["resend_after"] == 60
    assert outbox == [{"to": new_user.email, "code": outbox[0]["code"], "purpose": "verify_email"}]

    response = _verify(pg_client, new_user.email, outbox[0]["code"])
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "active"
    assert response.json()["email_verified_at"] is not None
    assert _login(pg_client, new_user.email, PASSWORD).status_code == 200


def test_code_is_stored_hashed_with_10_minute_expiry(pg_client, pg_db, outbox, new_user):
    _send(pg_client, new_user.email)
    code = outbox[0]["code"]
    otp = pg_db.scalar(select(EmailOtp).where(EmailOtp.email == new_user.email))
    assert len(code) == 6 and code.isdigit()
    assert code.encode() not in bytes(otp.code_hash)
    assert otp.expires_at - otp.created_at == timedelta(minutes=10)
    assert otp.max_attempts == 5


def test_wrong_code_reports_attempts_left(pg_client, outbox, new_user):
    _send(pg_client, new_user.email)
    response = _verify(pg_client, new_user.email, _wrong(outbox[0]["code"]))
    assert response.status_code == 400
    assert response.json()["code"] == "otp_invalid"
    assert response.json()["attempts_left"] == 4


def test_attempt_limit_locks_the_code(pg_client, outbox, new_user):
    _send(pg_client, new_user.email)
    code = outbox[0]["code"]
    for _ in range(4):
        assert _verify(pg_client, new_user.email, _wrong(code)).status_code == 400

    fifth = _verify(pg_client, new_user.email, _wrong(code))
    assert fifth.status_code == 429
    assert fifth.json()["code"] == "otp_too_many_attempts"

    # Even the right code no longer works
    response = _verify(pg_client, new_user.email, code)
    assert response.status_code == 429
    assert response.json()["code"] == "otp_too_many_attempts"


def test_expired_code_is_rejected(pg_client, pg_db, outbox, new_user):
    _send(pg_client, new_user.email)
    _expire_open_code(pg_db, new_user.email, "verify_email")

    response = _verify(pg_client, new_user.email, outbox[0]["code"])
    assert response.status_code == 400
    assert response.json()["code"] == "otp_expired"


def test_code_works_only_once(pg_client, outbox, new_user):
    _send(pg_client, new_user.email)
    code = outbox[0]["code"]
    assert _verify(pg_client, new_user.email, code).status_code == 200
    response = _verify(pg_client, new_user.email, code)
    assert response.status_code == 400
    assert response.json()["code"] == "otp_invalid"


def test_resend_cooldown_is_silent(pg_client, outbox, new_user):
    first = _send(pg_client, new_user.email)
    second = _send(pg_client, new_user.email)  # within 60 s
    assert second.status_code == 200
    assert second.json() == first.json()
    assert len(outbox) == 1


def test_send_gives_same_answer_for_unknown_and_verified_emails(pg_client, outbox, new_user, active_user):
    real = _send(pg_client, new_user.email)
    unknown = _send(pg_client, "nobody-here@example.com")
    verified = _send(pg_client, active_user.email)
    assert real.status_code == unknown.status_code == verified.status_code == 200
    assert real.json() == unknown.json() == verified.json()
    assert [mail["to"] for mail in outbox] == [new_user.email]


def test_verification_code_cannot_reset_password(pg_client, outbox, make_user):
    user = make_user(status="active")  # active, email not yet verified
    _send(pg_client, user.email)
    response = _verify_reset(pg_client, user.email, outbox[0]["code"])
    assert response.status_code == 400


# ---------- rate limits and failures ----------


def test_per_ip_limit_applies_to_every_email(pg_client, pg_db, outbox, new_user):
    pg_db.execute(text("update gig.platform_settings set value_int = 2 where key = 'email_otp_ip_sends_per_hour'"))
    pg_db.commit()

    assert _send(pg_client, new_user.email).status_code == 200
    assert _forgot(pg_client, "someone@example.com").status_code == 404  # still counts toward the limit

    for response in (_send(pg_client, "other@example.com"), _forgot(pg_client, new_user.email)):
        assert response.status_code == 429
        assert response.json()["code"] == "rate_limited"
        assert response.headers["Retry-After"] == "3600"


def test_missing_email_config_returns_generic_503(pg_client, monkeypatch, outbox, new_user):
    monkeypatch.setattr(settings, "BREVO_API_KEY", None)
    response = _send(pg_client, new_user.email)
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Email is temporarily unavailable. Please try again later",
        "code": "email_unavailable",
    }
    assert outbox == []


def test_brevo_failure_does_not_change_the_reply(pg_client, monkeypatch, outbox, new_user):
    """Sending happens after the reply (BackgroundTasks); a Brevo error is only logged."""
    from app.integrations import email_client

    monkeypatch.setattr(service, "send_otp_email", email_client.send_otp_email)
    monkeypatch.setattr(
        email_client.httpx, "post", lambda *a, **k: email_client.httpx.Response(500, text="server error")
    )
    response = _send(pg_client, new_user.email)
    assert response.status_code == 200


# ---------- password reset by email ----------


def test_full_email_reset_flow(pg_client, pg_db, outbox, active_user):
    response = _forgot(pg_client, active_user.email)
    assert response.status_code == 200, response.text
    code = outbox[-1]["code"]
    assert outbox[-1]["purpose"] == "reset_password"

    response = _verify_reset(pg_client, active_user.email, code)
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    token = response.json()["reset_token"]

    response = pg_client.post("/auth/password/reset", json={"reset_token": token, "new_password": NEW_PASSWORD})
    assert response.status_code == 200, response.text
    assert _login(pg_client, active_user.email, PASSWORD).status_code == 401
    assert _login(pg_client, active_user.email, NEW_PASSWORD).status_code == 200
    assert outbox[-1] == {"to": active_user.email, "subject": "Your GIG password was changed"}

    stored = pg_db.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == active_user.id))
    assert stored.channel == "email" and stored.used_at is not None

    # The code and the token are both used up
    assert _verify_reset(pg_client, active_user.email, code).status_code == 400
    again = pg_client.post("/auth/password/reset", json={"reset_token": token, "new_password": "another-pass-789"})
    assert again.status_code == 400
    open_codes = pg_db.scalar(
        select(func.count()).select_from(EmailOtp).where(
            EmailOtp.email == active_user.email, EmailOtp.consumed_at.is_(None), EmailOtp.superseded_at.is_(None)
        )
    )
    assert open_codes == 0


def test_forgot_says_when_no_account_uses_the_email(pg_client, pg_db, outbox):
    response = _forgot(pg_client, "no-such-account@example.com")
    assert response.status_code == 404
    assert response.json() == {
        "detail": "No GIG account is registered with this email",
        "code": "account_not_found",
    }
    assert outbox == []
    assert pg_db.scalar(select(func.count()).select_from(EmailOtp).where(EmailOtp.email == "no-such-account@example.com")) == 0


def test_forgot_treats_deleted_accounts_as_not_registered(pg_client, make_user, outbox):
    deleted = make_user(status="deactivated", deleted_at=datetime.now(timezone.utc))
    assert _forgot(pg_client, deleted.email).status_code == 404
    assert outbox == []


def test_forgot_sends_nothing_to_registered_accounts_that_cannot_reset(pg_client, outbox, active_user, new_user):
    first = _forgot(pg_client, active_user.email)
    not_active = _forgot(pg_client, new_user.email)  # registered, not activated yet
    cooldown = _forgot(pg_client, active_user.email)  # within 60 s
    assert first.status_code == not_active.status_code == cooldown.status_code == 200
    assert first.json() == not_active.json() == cooldown.json()
    assert [mail["to"] for mail in outbox] == [active_user.email]


def test_reset_code_wrong_and_expired(pg_client, pg_db, outbox, active_user):
    _forgot(pg_client, active_user.email)
    code = outbox[-1]["code"]
    wrong = _verify_reset(pg_client, active_user.email, _wrong(code))
    assert wrong.status_code == 400 and wrong.json()["attempts_left"] == 4

    _expire_open_code(pg_db, active_user.email, "reset_password")
    expired = _verify_reset(pg_client, active_user.email, code)
    assert expired.status_code == 400 and expired.json()["code"] == "otp_expired"
