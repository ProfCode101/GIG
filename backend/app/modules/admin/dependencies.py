"""Admin-only access.

An admin is an account that BOTH
  - has an 'admin' row in staff_roles (there is no user_type column), and
  - has an email ending in @admin.gig.com.
Admin accounts are created only with `python -m app.modules.admin.make_admin`; nobody can register
an @admin.gig.com email on the website (see auth/service.py register_user).

No or invalid login token -> 401 (from CurrentUser). Signed in but not an admin -> 403.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.users.models import StaffRole, User

ADMIN_EMAIL_DOMAIN = "admin.gig.com"

Database = Annotated[Session, Depends(get_db)]


def is_admin_email(email: str | None) -> bool:
    return bool(email) and email.lower().endswith("@" + ADMIN_EMAIL_DOMAIN)


def is_admin(db: Session, user: User) -> bool:
    staff_role = db.get(StaffRole, user.id)
    return staff_role is not None and staff_role.role == "admin" and is_admin_email(user.email)


def get_admin(user: CurrentUser, db: Database) -> User:
    if not is_admin(db, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


AdminUser = Annotated[User, Depends(get_admin)]
