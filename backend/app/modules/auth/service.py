"""Auth logic: signup, phone verification (OTP), login and password reset."""

import hmac
import secrets
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from math import ceil

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import DB_SCHEMA
from app.core.security import (
    create_access_token,
    hash_identifier,
    hash_otp_code,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.integrations.sms_client import send_sms
from app.modules.auth.models import AuthAttempt, PasswordResetToken, PhoneOtp
from app.modules.auth.schemas import AccountOut, LoginOut, RegisterRequest, ResetTokenOut
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User

OTP_PURPOSE = "verify_phone"
RESET_OTP_PURPOSE = "password_reset"

# Used when an email does not exist, so a wrong email takes as long to answer as a wrong password.
_DUMMY_HASH = hash_password("not-a-real-password")


class AuthError(Exception):
    """Base class for auth problems. Each child says which HTTP status it means."""

    status_code = 400


class AuthUnavailable(AuthError):
    status_code = 503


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


class InvalidCredentials(AuthError):
    status_code = 401


class AccountLocked(AuthError):
    status_code = 429


class TooManyLoginAttempts(AuthError):
    status_code = 429


class AccountNotActive(AuthError):
    status_code = 403


class InvalidResetToken(AuthError):
    status_code = 400


# ---------- small helpers ----------


def _setting(db: Session, key: str) -> int:
    """Read a number from the platform_settings table (e.g. how long an OTP lives)."""
    value = db.scalar(
        text(f"select value_int from {DB_SCHEMA}.platform_settings where key = :key"), {"key": key}
    )
    if value is None:
        raise AuthUnavailable("Authentication settings are missing. Apply the database migrations.")
    return int(value)


def _require_auth_config() -> None:
    if not settings.JWT_SECRET_KEY:
        raise AuthUnavailable("Authentication signing key is not configured")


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


def get_account(db: Session, user: User) -> AccountOut:
    """The public view of an account, including its roles."""
    return _to_account(user, _get_roles(db, user.id))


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


# ---------- phone OTP (shared by phone verification and password reset) ----------


def _issue_otp(db: Session, user: User, phone: str, purpose: str, client_ip: str | None) -> str:
    """Create a 6-digit code for this phone and purpose. Returns the plain code (only the hash is saved).

    Raises OtpTooSoon / OtpDailyLimit when the phone has asked for too many codes.
    Does not commit: the caller commits, then sends the code.
    """
    ttl = _setting(db, "otp_ttl_seconds")
    max_attempts = _setting(db, "otp_max_attempts")
    cooldown = _setting(db, "otp_resend_cooldown_seconds")
    per_day = _setting(db, "otp_max_sends_per_day")
    now = db.scalar(select(func.now()))

    # Rule 1: wait between sends
    last_sent = db.scalar(
        select(func.max(PhoneOtp.created_at)).where(
            PhoneOtp.phone_e164 == phone, PhoneOtp.purpose == purpose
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
            PhoneOtp.purpose == purpose,
            PhoneOtp.created_at > now - timedelta(hours=24),
        )
    )
    if sent_today >= per_day:
        raise OtpDailyLimit("Too many codes requested today. Please try again tomorrow")

    # Cancel any older code that is still open (only one open code per phone and purpose is allowed)
    db.execute(
        update(PhoneOtp)
        .where(
            PhoneOtp.phone_e164 == phone,
            PhoneOtp.purpose == purpose,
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
            purpose=purpose,
            # The purpose is part of the hash, so a signup code can never be used for a reset
            code_hash=hash_otp_code(phone, purpose, code),
            expires_at=now + timedelta(seconds=ttl),
            max_attempts=max_attempts,
            request_ip=_to_ip(client_ip),
        )
    )
    return code


def _consume_otp(db: Session, phone: str, purpose: str, code: str) -> PhoneOtp:
    """Check a code. If it is right, mark it used (not yet committed) and return it.

    Wrong, expired and over-limit codes are saved before the error is raised.
    """
    otp = db.scalar(
        select(PhoneOtp)
        .where(
            PhoneOtp.phone_e164 == phone,
            PhoneOtp.purpose == purpose,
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

    expected = hash_otp_code(phone, purpose, code)
    if not hmac.compare_digest(expected, bytes(otp.code_hash)):
        otp.attempts += 1
        db.commit()  # save the wrong attempt before answering
        raise InvalidOtp("Invalid or expired code")

    otp.consumed_at = now
    return otp


def send_phone_otp(db: Session, phone: str, client_ip: str | None) -> None:
    """Create a 6-digit code for an unverified phone and 'text' it."""
    _require_auth_config()
    user = db.scalar(
        select(User).where(User.mobile_e164 == phone, User.deleted_at.is_(None)).with_for_update()
    )
    if user is None or user.mobile_verified_at is not None:
        # Do nothing, but the caller gives the same answer as for a real send,
        # so nobody can use this endpoint to find out which numbers are registered.
        return

    code = _issue_otp(db, user, phone, OTP_PURPOSE, client_ip)
    db.commit()  # save first, then send, so the code exists by the time it arrives

    ttl = _setting(db, "otp_ttl_seconds")
    send_sms(phone, f"Your verification code is {code}. It expires in {ttl // 60} minutes.")


def verify_phone_otp(db: Session, phone: str, code: str) -> AccountOut:
    """Check the code. If it is right, mark the phone as verified."""
    _require_auth_config()
    otp = _consume_otp(db, phone, OTP_PURPOSE, code)

    # Correct code
    user = db.scalar(select(User).where(User.mobile_e164 == phone).with_for_update())
    user.mobile_verified_at = otp.consumed_at
    if user.status == "pending_verification":
        user.status = "active"
    db.commit()

    return _to_account(user, _get_roles(db, user.id))


# ---------- password reset (by SMS) ----------
#
# 1. request_password_reset: text a code to the account's verified phone.
# 2. verify_reset_otp:       a correct code is exchanged for a long, single-use reset token.
# 3. reset_password:         the token sets the new password and logs out every older login.


def _can_reset(user: User | None) -> bool:
    """Only live, active accounts whose phone has been verified can reset by SMS."""
    return (
        user is not None
        and user.deleted_at is None
        and user.status == "active"
        and user.mobile_verified_at is not None
    )


def _log_reset_request(db: Session, phone: str, user_id, ip, reason: str | None) -> None:
    db.add(
        AuthAttempt(
            kind="reset_request",
            identifier_hmac=hash_identifier(phone),  # the phone itself is never stored here
            user_id=user_id,
            ip=ip or ip_address("0.0.0.0"),
            success=reason is None,
            failure_reason=reason,
        )
    )


def request_password_reset(db: Session, phone: str, client_ip: str | None) -> None:
    """Step 1. Text a reset code if this phone belongs to an account that can reset.

    Never raises for an unknown phone or a rate limit: the caller always gives the same
    answer, so nobody can use this endpoint to find out which numbers are registered.
    """
    _require_auth_config()
    ip = _to_ip(client_ip)
    user = db.scalar(
        select(User).where(User.mobile_e164 == phone, User.deleted_at.is_(None)).with_for_update()
    )
    if not _can_reset(user):
        _log_reset_request(db, phone, user.id if user else None, ip, "bad_credentials")
        db.commit()
        return

    try:
        code = _issue_otp(db, user, phone, RESET_OTP_PURPOSE, client_ip)
    except (OtpTooSoon, OtpDailyLimit):
        db.rollback()
        _log_reset_request(db, phone, user.id, ip, "rate_limited")
        db.commit()
        return

    _log_reset_request(db, phone, user.id, ip, None)
    db.commit()  # save first, then send

    ttl = _setting(db, "otp_ttl_seconds")
    send_sms(
        phone,
        f"Your password reset code is {code}. It expires in {ttl // 60} minutes. "
        "If you did not ask for this, ignore this message.",
    )


def verify_reset_otp(db: Session, phone: str, code: str, client_ip: str | None) -> ResetTokenOut:
    """Step 2. Exchange a correct reset code for a single-use reset token."""
    _require_auth_config()
    otp = _consume_otp(db, phone, RESET_OTP_PURPOSE, code)

    user = db.scalar(select(User).where(User.id == otp.user_id).with_for_update())
    if not _can_reset(user):
        # The account changed (suspended, deleted...) after the code was sent
        db.commit()  # keep the code used up
        raise InvalidOtp("Invalid or expired code")

    now = otp.consumed_at
    ttl = _setting(db, "sms_reset_token_ttl_seconds")

    # Only one live reset token per user: cancel any older one first
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )
    db.flush()

    token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(token),  # only the scrambled token is saved
            channel="sms",
            expires_at=now + timedelta(seconds=ttl),
            requester_ip=_to_ip(client_ip),
        )
    )
    db.commit()

    return ResetTokenOut(reset_token=token, expires_in=ttl)


def reset_password(db: Session, token: str, new_password: str) -> None:
    """Step 3. Use a reset token to set a new password."""
    _require_auth_config()
    reset = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_reset_token(token))
        .with_for_update()
    )
    if reset is None or reset.used_at is not None or reset.invalidated_at is not None:
        raise InvalidResetToken("This reset request is invalid or has expired. Please start again")

    now = db.scalar(select(func.now()))
    if reset.expires_at <= now:
        reset.invalidated_at = now
        db.commit()
        raise InvalidResetToken("This reset request is invalid or has expired. Please start again")

    user = db.scalar(select(User).where(User.id == reset.user_id).with_for_update())
    if not _can_reset(user):
        reset.invalidated_at = now
        db.commit()
        raise InvalidResetToken("This reset request is invalid or has expired. Please start again")

    user.password_hash = hash_password(new_password)
    # Every login token issued before this moment stops working (see auth/dependencies.py)
    user.password_updated_at = now
    # Proving the phone is enough to lift a lockout from wrong passwords
    user.failed_login_attempts = 0
    user.locked_until = None
    reset.used_at = now
    db.commit()

    send_sms(
        user.mobile_e164,
        "Your password was changed. If this was not you, contact support right away.",
    )


# ---------- login ----------


def _log_login_attempt(db: Session, email: str, user_id, ip, success: bool, reason: str | None = None) -> None:
    """Write one row to the login log. The email itself is never stored, only a scrambled form."""
    db.add(
        AuthAttempt(
            kind="login",
            identifier_hmac=hash_identifier(email),
            user_id=user_id,
            ip=ip,
            success=success,
            failure_reason=reason,
        )
    )


def login(db: Session, email: str, password: str, client_ip: str | None) -> LoginOut:
    _require_auth_config()
    ip = _to_ip(client_ip) or ip_address("0.0.0.0")
    now = db.scalar(select(func.now()))

    # Check 1: too many wrong passwords from this network in the last hour?
    recent_failures = db.scalar(
        select(func.count())
        .select_from(AuthAttempt)
        .where(
            AuthAttempt.kind == "login",
            AuthAttempt.ip == ip,
            AuthAttempt.failure_reason == "bad_credentials",
            AuthAttempt.created_at > now - timedelta(hours=1),
        )
    )
    if recent_failures >= _setting(db, "login_ip_failures_per_hour"):
        _log_login_attempt(db, email, None, ip, False, "rate_limited")
        db.commit()
        raise TooManyLoginAttempts("Too many failed logins from your network. Please try again later")

    user = db.scalar(
        select(User).where(User.email == email, User.deleted_at.is_(None)).with_for_update()
    )

    # Check 2: unknown email. Say the same thing as for a wrong password.
    if user is None or user.password_hash is None:
        verify_password(password, _DUMMY_HASH)
        _log_login_attempt(db, email, None, ip, False, "bad_credentials")
        db.commit()
        raise InvalidCredentials("Incorrect email or password")

    # Check 3: is the account locked after too many wrong passwords?
    if user.locked_until is not None and user.locked_until > now:
        minutes = ceil((user.locked_until - now).total_seconds() / 60)
        _log_login_attempt(db, email, user.id, ip, False, "locked")
        db.commit()
        raise AccountLocked(f"Too many wrong passwords. Please try again in {minutes} minutes")

    # Check 4: the password itself
    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= _setting(db, "login_max_failures"):
            user.locked_until = now + timedelta(seconds=_setting(db, "lockout_seconds"))
            user.failed_login_attempts = 0  # fresh start once the lock ends
        _log_login_attempt(db, email, user.id, ip, False, "bad_credentials")
        db.commit()  # save the wrong attempt before answering
        raise InvalidCredentials("Incorrect email or password")

    # Check 5: the password is right, but is the account allowed in?
    if user.status != "active":
        _log_login_attempt(db, email, user.id, ip, False, "blocked_status")
        db.commit()
        if user.status == "pending_verification":
            raise AccountNotActive("Please verify your phone number first")
        raise AccountNotActive("This account is not available")

    # Success
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    _log_login_attempt(db, email, user.id, ip, True)
    db.commit()

    return LoginOut(
        access_token=create_access_token(user.id),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        account=get_account(db, user),
    )
