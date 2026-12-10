import secrets
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password, hash_reset_token
from app.modules.auth import service
from app.modules.auth.models import EmailOtp, PasswordResetToken
from app.modules.users.models import User

PASSWORD = "old-password-123"
NEW_PASSWORD = "brand-new-password-456"


@pytest.fixture
def outbox(monkeypatch):
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(settings, "EMAIL_DEBUG_CONSOLE", True)
    monkeypatch.setattr(service, "send_otp_email", lambda to, code, *_: sent.append((to, code)))
    monkeypatch.setattr(service, "send_notice_email", lambda to, subject, _: sent.append((to, subject)))
    return sent


def _random_phone() -> str:
    return f"+88017{secrets.randbelow(10**8):08d}"


@pytest.fixture
def make_user(pg_db):
    def make(**overrides) -> User:
        values = dict(
            full_name="Reset Tester",
            email=f"reset-{secrets.token_hex(6)}@example.com",
            mobile_e164=_random_phone(),
            email_verified_at=datetime.now(timezone.utc) - timedelta(days=1),
            password_hash=hash_password(PASSWORD),
            password_updated_at=datetime.now(timezone.utc) - timedelta(days=1),
            status="active",
        )
        values.update(overrides)
        user = User(**values)
        pg_db.add(user)
        pg_db.commit()
        return user

    return make


@pytest.fixture
def user(make_user):
    return make_user()


def _get_reset_token(client, outbox, email) -> str:
    response = client.post("/auth/password/email/forgot", json={"email": email})
    assert response.status_code == 200, response.text
    response = client.post("/auth/password/email/verify-otp", json={"email": email, "code": outbox[-1][1]})
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    return response.json()["reset_token"]


def _reset(client, token, password=NEW_PASSWORD):
    return client.post("/auth/password/reset", json={"reset_token": token, "new_password": password})


def _login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_full_reset_flow_changes_password(pg_client, pg_db, outbox, user):
    token = _get_reset_token(pg_client, outbox, user.email)
    assert len(token) >= 40

    response = _reset(pg_client, token)
    assert response.status_code == 200, response.text

    assert _login(pg_client, user.email, PASSWORD).status_code == 401
    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200
    # The owner is told about the change
    assert outbox[-1] == (user.email, "Your GIG password was changed")

    # Only the hash of the token is stored
    stored = pg_db.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    assert stored.channel == "email"
    assert stored.used_at is not None
    assert token.encode() not in bytes(stored.token_hash)


def test_reset_signs_out_tokens_issued_before_it(pg_client, outbox, user):
    old_token = jwt.encode(
        {"sub": str(user.id), "iat": datetime.now(timezone.utc) - timedelta(seconds=10),
         "exp": datetime.now(timezone.utc) + timedelta(minutes=30)},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    headers = {"Authorization": f"Bearer {old_token}"}
    assert pg_client.get("/auth/me", headers=headers).status_code == 200

    assert _reset(pg_client, _get_reset_token(pg_client, outbox, user.email)).status_code == 200

    assert pg_client.get("/auth/me", headers=headers).status_code == 401
    fresh = _login(pg_client, user.email, NEW_PASSWORD).json()["access_token"]
    assert pg_client.get("/auth/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200


def test_phone_reset_routes_are_unavailable(pg_client):
    assert pg_client.post("/auth/password/forgot", json={"phone": "+8801712345678"}).status_code == 404
    assert pg_client.post(
        "/auth/password/verify-otp", json={"phone": "+8801712345678", "code": "123456"}
    ).status_code == 404


def test_legacy_sms_reset_token_is_rejected(pg_client, pg_db, user):
    user.mobile_verified_at = datetime.now(timezone.utc) - timedelta(days=1)
    token = secrets.token_urlsafe(32)
    pg_db.add(PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(token),
        channel="sms",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    ))
    pg_db.commit()

    assert _reset(pg_client, token).status_code == 400
    assert _login(pg_client, user.email, PASSWORD).status_code == 200


def test_reset_token_works_only_once(pg_client, outbox, user):
    token = _get_reset_token(pg_client, outbox, user.email)
    assert _reset(pg_client, token).status_code == 200
    assert _reset(pg_client, token, "another-password-789").status_code == 400
    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200


def test_expired_reset_token_is_rejected(pg_client, pg_db, outbox, user):
    token = _get_reset_token(pg_client, outbox, user.email)
    stored = pg_db.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    stored.expires_at = stored.created_at - timedelta(seconds=1)
    pg_db.commit()

    assert _reset(pg_client, token).status_code == 400
    assert _login(pg_client, user.email, PASSWORD).status_code == 200


def test_unknown_reset_token_is_rejected(pg_client):
    assert _reset(pg_client, secrets.token_urlsafe(32)).status_code == 400


def test_new_reset_token_cancels_the_older_one(pg_client, pg_db, outbox, user):
    first = _get_reset_token(pg_client, outbox, user.email)
    # Skip the resend cooldown by moving the first code back in time
    for otp in pg_db.scalars(select(EmailOtp).where(EmailOtp.user_id == user.id)):
        otp.created_at -= timedelta(minutes=5)
        otp.expires_at -= timedelta(minutes=5)
    pg_db.commit()
    second = _get_reset_token(pg_client, outbox, user.email)

    assert _reset(pg_client, first).status_code == 400
    assert _reset(pg_client, second).status_code == 200


def test_reset_lifts_a_lockout(pg_client, pg_db, outbox, make_user):
    user = make_user(failed_login_attempts=3, locked_until=datetime.now(timezone.utc) + timedelta(minutes=10))
    assert _login(pg_client, user.email, PASSWORD).status_code == 429

    assert _reset(pg_client, _get_reset_token(pg_client, outbox, user.email)).status_code == 200

    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200


def test_new_password_follows_the_password_rules(pg_client, outbox, user):
    token = _get_reset_token(pg_client, outbox, user.email)
    assert _reset(pg_client, token, "short").status_code == 422
    assert _reset(pg_client, token, "x" * 73).status_code == 422
    assert _login(pg_client, user.email, PASSWORD).status_code == 200
