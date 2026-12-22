"""Creating admin accounts: from the admin sign-up page (with the team's admin code) or the make_admin command.

Admin emails end in @admin.gig.com. Nobody can receive mail there, so instead of an emailed code the
sign-up page asks for ADMIN_SIGNUP_CODE, a secret the team shares. Without it set, admin sign-up is off.
"""

import hmac
import secrets
from datetime import datetime, timezone
from os import getenv

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.modules.admin.dependencies import ADMIN_EMAIL_DOMAIN, is_admin_email
from app.modules.admin.schemas import AdminRegister
from app.modules.users.models import StaffRole, User


def placeholder_phone(db: Session, prefix: str = "+88013") -> str:
    """A unique, valid-looking mobile number for accounts that don't have one (admins, demo members)."""
    while True:
        phone = f"{prefix}{secrets.randbelow(10**8):08d}"
        if not db.query(User.id).filter(User.mobile_e164 == phone).first():
            return phone


def create_admin(db: Session, full_name: str, email: str, password: str, phone: str | None = None) -> User:
    email = email.strip().lower()
    if not is_admin_email(email):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Admin emails must end in @{ADMIN_EMAIL_DOMAIN}")
    if db.query(User.id).filter(User.email == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "This admin email is already registered. Sign in instead")

    now = datetime.now(timezone.utc)
    user = User(
        full_name=full_name,
        email=email,
        email_verified_at=now,  # nobody receives mail at this address; the admin code stands in for it
        mobile_e164=phone or placeholder_phone(db),
        password_hash=hash_password(password),
        password_updated_at=now,
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(StaffRole(user_id=user.id, role="admin"))
    db.commit()
    return user


def register_admin(db: Session, data: AdminRegister) -> User:
    expected = getenv("ADMIN_SIGNUP_CODE") or ""
    if not expected:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin sign-up is turned off on this server")
    if not hmac.compare_digest(data.admin_code.encode(), expected.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That admin code is not correct")
    return create_admin(db, data.full_name, data.email, data.password.get_secret_value())
