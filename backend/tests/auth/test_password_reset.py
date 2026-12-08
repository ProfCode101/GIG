import re
import secrets
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password
from app.modules.auth import service
from app.modules.auth.models import AuthAttempt, PasswordResetToken, PhoneOtp
from app.modules.users.models import User

PASSWORD = "old-password-123"
NEW_PASSWORD = "brand-new-password-456"


@pytest.fixture
def sms(monkeypatch):
    """Capture texts instead of 'sending' them."""
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(service, "send_sms", lambda phone, message: sent.append((phone, message)))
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
            mobile_verified_at=datetime.now(timezone.utc) - timedelta(days=1),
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


def _code_from(sms) -> str:
    return re.search(r"\b(\d{6})\b", sms[-1][1]).group(1)


def _forgot(client, phone):
    response = client.post("/auth/password/forgot", json={"phone": phone})
    assert response.status_code == 200, response.text
    return response.json()


def _get_reset_token(client, sms, phone) -> str:
    _forgot(client, phone)
    response = client.post("/auth/password/verify-otp", json={"phone": phone, "code": _code_from(sms)})
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    return response.json()["reset_token"]


def _reset(client, token, password=NEW_PASSWORD):
    return client.post("/auth/password/reset", json={"reset_token": token, "new_password": password})


def _login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_full_reset_flow_changes_password(pg_client, pg_db, sms, user):
    token = _get_reset_token(pg_client, sms, user.mobile_e164)
    assert len(token) >= 40

    response = _reset(pg_client, token)
    assert response.status_code == 200, response.text

    assert _login(pg_client, user.email, PASSWORD).status_code == 401
    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200
    # The owner is told about the change
    assert sms[-1][0] == user.mobile_e164
    assert "password was changed" in sms[-1][1]

    # Only the hash of the token is stored
    stored = pg_db.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    assert stored.channel == "sms"
    assert stored.used_at is not None
    assert token.encode() not in bytes(stored.token_hash)


def test_reset_signs_out_tokens_issued_before_it(pg_client, sms, user):
    old_token = jwt.encode(
        {"sub": str(user.id), "iat": datetime.now(timezone.utc) - timedelta(seconds=10),
         "exp": datetime.now(timezone.utc) + timedelta(minutes=30)},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    headers = {"Authorization": f"Bearer {old_token}"}
    assert pg_client.get("/auth/me", headers=headers).status_code == 200

    assert _reset(pg_client, _get_reset_token(pg_client, sms, user.mobile_e164)).status_code == 200

    assert pg_client.get("/auth/me", headers=headers).status_code == 401
    fresh = _login(pg_client, user.email, NEW_PASSWORD).json()["access_token"]
    assert pg_client.get("/auth/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200


@pytest.mark.parametrize(
    "overrides",
    [
        {},  # no account with this phone at all (the user below is not created)
        {"mobile_verified_at": None, "status": "pending_verification"},
        {"status": "suspended"},
    ],
)
def test_forgot_gives_same_answer_and_sends_nothing_when_reset_not_allowed(
    pg_client, pg_db, sms, make_user, overrides
):
    phone = make_user(**overrides).mobile_e164 if overrides else _random_phone()
    real = make_user()

    expected = _forgot(pg_client, real.mobile_e164)
    sms.clear()
    assert _forgot(pg_client, phone) == expected
    assert sms == []
    assert pg_db.scalar(
        select(func.count()).select_from(PhoneOtp).where(PhoneOtp.phone_e164 == phone)
    ) == 0


def test_forgot_is_rate_limited_silently(pg_client, pg_db, sms, user):
    first = _forgot(pg_client, user.mobile_e164)
    second = _forgot(pg_client, user.mobile_e164)  # inside the resend cooldown

    assert first == second
    assert len(sms) == 1
    reasons = pg_db.scalars(
        select(AuthAttempt.failure_reason)
        .where(AuthAttempt.user_id == user.id, AuthAttempt.kind == "reset_request")
        .order_by(AuthAttempt.created_at)
    ).all()
    assert sorted(reasons, key=str) == sorted([None, "rate_limited"], key=str)


def test_wrong_codes_are_limited(pg_client, sms, user):
    _forgot(pg_client, user.mobile_e164)
    right = _code_from(sms)
    wrong = "000000" if right != "000000" else "111111"

    for _ in range(5):  # otp_max_attempts
        response = pg_client.post("/auth/password/verify-otp", json={"phone": user.mobile_e164, "code": wrong})
        assert response.status_code == 400

    response = pg_client.post("/auth/password/verify-otp", json={"phone": user.mobile_e164, "code": right})
    assert response.status_code == 429


def test_signup_code_cannot_be_used_for_reset(pg_client, pg_db, user):
    code = service._issue_otp(pg_db, user, user.mobile_e164, service.OTP_PURPOSE, None)
    pg_db.commit()

    response = pg_client.post("/auth/password/verify-otp", json={"phone": user.mobile_e164, "code": code})
    assert response.status_code == 400


def test_reset_token_works_only_once(pg_client, sms, user):
    token = _get_reset_token(pg_client, sms, user.mobile_e164)
    assert _reset(pg_client, token).status_code == 200
    assert _reset(pg_client, token, "another-password-789").status_code == 400
    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200


def test_expired_reset_token_is_rejected(pg_client, pg_db, sms, user):
    token = _get_reset_token(pg_client, sms, user.mobile_e164)
    stored = pg_db.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    stored.expires_at = stored.created_at - timedelta(seconds=1)
    pg_db.commit()

    assert _reset(pg_client, token).status_code == 400
    assert _login(pg_client, user.email, PASSWORD).status_code == 200


def test_unknown_reset_token_is_rejected(pg_client):
    assert _reset(pg_client, secrets.token_urlsafe(32)).status_code == 400


def test_new_reset_token_cancels_the_older_one(pg_client, pg_db, sms, user):
    first = _get_reset_token(pg_client, sms, user.mobile_e164)
    # Skip the resend cooldown by moving the first code back in time
    for otp in pg_db.scalars(select(PhoneOtp).where(PhoneOtp.user_id == user.id)):
        otp.created_at -= timedelta(minutes=5)
        otp.expires_at -= timedelta(minutes=5)
    pg_db.commit()
    second = _get_reset_token(pg_client, sms, user.mobile_e164)

    assert _reset(pg_client, first).status_code == 400
    assert _reset(pg_client, second).status_code == 200


def test_reset_lifts_a_lockout(pg_client, pg_db, sms, make_user):
    user = make_user(failed_login_attempts=3, locked_until=datetime.now(timezone.utc) + timedelta(minutes=10))
    assert _login(pg_client, user.email, PASSWORD).status_code == 429

    assert _reset(pg_client, _get_reset_token(pg_client, sms, user.mobile_e164)).status_code == 200

    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200


def test_new_password_follows_the_password_rules(pg_client, sms, user):
    token = _get_reset_token(pg_client, sms, user.mobile_e164)
    assert _reset(pg_client, token, "short").status_code == 422
    assert _reset(pg_client, token, "x" * 73).status_code == 422
    assert _login(pg_client, user.email, PASSWORD).status_code == 200
