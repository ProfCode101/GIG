"""Auth logic: signup and phone verification (OTP)."""

import hmac
import secrets
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import DB_SCHEMA
from app.core.security import hash_otp_code, hash_password
from app.integrations.sms_client import send_sms
from app.modules.auth.models import PhoneOtp
from app.modules.auth.schemas import AccountOut, RegisterRequest
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User

OTP_PURPOSE = "verify_phone"


class AuthError(Exception):
    """Base class for auth problems. Each child says which HTTP status it means."""

    status_code = 400


class EmailAlreadyUsed(AuthError):
    status_code = 409


class PhoneAlreadyUsed(AuthError):
    status_code = 409


class OtpTooSoon(AuthError):
    status_code = 429


class OtpDailyLimit(AuthError):
    status_code = 429


class InvalidOtp(AuthError):
    status_code = 400


class OtpTooManyAttempts(AuthError):
    status_code = 429


# ---------- small helpers ----------


def _setting(db: Session, key: str) -> int:
    """Read a number from the platform_settings table (e.g. how long an OTP lives)."""
    value = db.scalar(
        text(f"select value_int from {DB_SCHEMA}.platform_settings where key = :key"), {"key": key}
    )
    if value is None:
        raise RuntimeError(f"Setting '{key}' is missing in platform_settings")
    return int(value)


def _to_ip(value: str | None):
    try:
        return ip_address(value) if value else None
    except ValueError:
        return None


def _get_roles(db: Session, user_id) -> list[str]:
    """A role is simply a row in the matching profile table."""
    roles = []
    if db.get(ClientProfile, user_id) is not None:
        roles.append("client")
    if db.get(GigWorkerProfile, user_id) is not None:
        roles.append("worker")
    return roles


def _to_account(user: User, roles: list[str]) -> AccountOut:
    return AccountOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.mobile_e164,
        status=user.status,
        phone_verified_at=user.mobile_verified_at,
        roles=roles,
    )


# ---------- signup ----------


def register_user(db: Session, data: RegisterRequest) -> AccountOut:
    if db.scalar(select(User.id).where(User.email == data.email)):
        raise EmailAlreadyUsed("This email is already registered")
    if db.scalar(select(User.id).where(User.mobile_e164 == data.phone)):
        raise PhoneAlreadyUsed("This phone number is already registered")

    user = User(
        full_name=data.full_name,
        email=data.email,
        mobile_e164=data.phone,
        password_hash=hash_password(data.password.get_secret_value()),
        password_updated_at=datetime.now(timezone.utc),
    )

    try:
        db.add(user)
        db.flush()

        profile_class = ClientProfile if data.role == "client" else GigWorkerProfile
        db.add(profile_class(user_id=user.id))

        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise EmailAlreadyUsed("Email or phone number is already registered") from exc
        raise

    return _to_account(user, [data.role])


# ---------- phone OTP ----------


def send_phone_otp(db: Session, phone: str, client_ip: str | None) -> None:
    """Create a 6-digit code for an unverified phone and 'text' it."""
    user = db.scalar(
        select(User).where(User.mobile_e164 == phone, User.deleted_at.is_(None)).with_for_update()
    )
    if user is None or user.mobile_verified_at is not None:
        # Do nothing, but the caller gives the same answer as for a real send,
        # so nobody can use this endpoint to find out which numbers are registered.
        return

    ttl = _setting(db, "otp_ttl_seconds")
    max_attempts = _setting(db, "otp_max_attempts")
    cooldown = _setting(db, "otp_resend_cooldown_seconds")
    per_day = _setting(db, "otp_max_sends_per_day")
    now = db.scalar(select(func.now()))

    # Rule 1: wait between sends
    last_sent = db.scalar(
        select(func.max(PhoneOtp.created_at)).where(
            PhoneOtp.phone_e164 == phone, PhoneOtp.purpose == OTP_PURPOSE
        )
    )
    if last_sent is not None and now - last_sent < timedelta(seconds=cooldown):
        wait = cooldown - int((now - last_sent).total_seconds())
        raise OtpTooSoon(f"Please wait {wait} seconds before asking for a new code")

    # Rule 2: limited sends per day
    sent_today = db.scalar(
        select(func.count())
        .select_from(PhoneOtp)
        .where(
            PhoneOtp.phone_e164 == phone,
            PhoneOtp.purpose == OTP_PURPOSE,
            PhoneOtp.created_at > now - timedelta(hours=24),
        )
    )
    if sent_today >= per_day:
        raise OtpDailyLimit("Too many codes requested today. Please try again tomorrow")

    # Cancel any older code that is still open (only one open code per phone is allowed)
    db.execute(
        update(PhoneOtp)
        .where(
            PhoneOtp.phone_e164 == phone,
            PhoneOtp.purpose == OTP_PURPOSE,
            PhoneOtp.consumed_at.is_(None),
            PhoneOtp.superseded_at.is_(None),
        )
        .values(superseded_at=func.now())
    )

    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        PhoneOtp(
            user_id=user.id,
            phone_e164=phone,
            purpose=OTP_PURPOSE,
            code_hash=hash_otp_code(phone, OTP_PURPOSE, code),  # only the scrambled code is saved
            expires_at=now + timedelta(seconds=ttl),
            max_attempts=max_attempts,
            request_ip=_to_ip(client_ip),
        )
    )
    db.commit()  # save first, then send, so the code exists by the time it arrives

    send_sms(phone, f"Your verification code is {code}. It expires in {ttl // 60} minutes.")


def verify_phone_otp(db: Session, phone: str, code: str) -> AccountOut:
    """Check the code. If it is right, mark the phone as verified."""
    otp = db.scalar(
        select(PhoneOtp)
        .where(
            PhoneOtp.phone_e164 == phone,
            PhoneOtp.purpose == OTP_PURPOSE,
            PhoneOtp.consumed_at.is_(None),
            PhoneOtp.superseded_at.is_(None),
        )
        .with_for_update()
    )
    if otp is None:
        raise InvalidOtp("Invalid or expired code")

    now = db.scalar(select(func.now()))

    if otp.expires_at <= now:
        otp.superseded_at = now  # close the expired code
        db.commit()
        raise InvalidOtp("Invalid or expired code")

    if otp.attempts >= otp.max_attempts:
        raise OtpTooManyAttempts("Too many wrong codes. Please request a new code")

    expected = hash_otp_code(phone, OTP_PURPOSE, code)
    if not hmac.compare_digest(expected, bytes(otp.code_hash)):
        otp.attempts += 1
        db.commit()  # save the wrong attempt before answering
        raise InvalidOtp("Invalid or expired code")

    # Correct code
    user = db.scalar(select(User).where(User.mobile_e164 == phone).with_for_update())
    otp.consumed_at = now
    user.mobile_verified_at = now
    if user.status == "pending_verification":
        user.status = "active"
    db.commit()

    return _to_account(user, _get_roles(db, user.id))