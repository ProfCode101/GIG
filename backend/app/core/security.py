"""Password hashing and login tokens (JWT)."""

from datetime import datetime, timedelta, timezone
from uuid import UUID
import hashlib
import hmac
import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

# bcrypt can only handle passwords up to 72 bytes
MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    """Turn a password into a scrambled string we can safely store."""
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Check a typed password against the stored scrambled string."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        # password too long, or the stored hash is not valid
        return False
def hash_identifier(value: str) -> bytes:
    """Scramble an email for the login log, so the real email is never stored there."""
    message = f"identifier:{value.strip().lower()}".encode("utf-8")
    return hmac.new(_secret_key().encode("utf-8"), message, hashlib.sha256).digest()

def _secret_key() -> str:
    if not settings.JWT_SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY is missing. Add it to your .env file.")
    return settings.JWT_SECRET_KEY


def create_access_token(user_id: UUID) -> str:
    """Make a login token that says 'this is user X' and expires after a while."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, _secret_key(), algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> tuple[UUID, int] | None:
    """Return (user id, issued-at in whole seconds) for a valid token, or None if it is fake or expired."""
    try:
        payload = jwt.decode(token, _secret_key(), algorithms=[settings.JWT_ALGORITHM])
        return UUID(payload["sub"]), int(payload["iat"])
    except (JWTError, KeyError, TypeError, ValueError):
        return None

def hash_otp_code(identifier: str, purpose: str, code: str) -> bytes:
    """Scramble an OTP code so the database never stores the real one."""
    message = f"{purpose}:{identifier}:{code}".encode("utf-8")
    return hmac.new(_secret_key().encode("utf-8"), message, hashlib.sha256).digest()

def hash_reset_token(token: str) -> bytes:
    """Scramble a password-reset token. The token is long and random, so a plain SHA-256 is enough."""
    return hashlib.sha256(token.encode("utf-8")).digest()
