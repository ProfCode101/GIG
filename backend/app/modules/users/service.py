from datetime import datetime, timezone
from sqlite3 import IntegrityError as SQLiteIntegrityError
from uuid import UUID

import bcrypt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserRead, UserUpdate


class UserError(Exception):
    pass


class UserNotFound(UserError):
    pass


class UserConflict(UserError):
    pass


class InvalidPassword(UserError):
    pass


def create_user(db: Session, data: UserCreate) -> UserRead:
    password = data.password.get_secret_value()
    password_bytes = password.encode("utf-8")
    if len(password) < 8 or len(password_bytes) > 72:
        raise InvalidPassword("Password must contain at least 8 characters and at most 72 UTF-8 bytes")

    user = User(
        full_name=data.full_name,
        email=data.email,
        mobile_e164=data.mobile_e164,
        password_hash=bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("ascii"),
        password_updated_at=datetime.now(timezone.utc),
    )
    db.add(user)
    return _save_user(db, user)


def list_users(db: Session, *, limit: int, offset: int) -> list[User]:
    statement = (
        select(User)
        .where(User.deleted_at.is_(None))
        .order_by(User.id)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement))


def get_user(db: Session, user_id: UUID, *, for_update: bool = False) -> User:
    statement = select(User).where(User.id == user_id, User.deleted_at.is_(None))
    if for_update:
        statement = statement.with_for_update()
    user = db.scalar(statement)
    if user is None:
        raise UserNotFound("User not found")
    return user


def update_user(db: Session, user_id: UUID, data: UserUpdate) -> UserRead:
    user = get_user(db, user_id, for_update=True)
    changes = data.model_dump(exclude_unset=True)
    if "email" in changes and changes["email"] != user.email:
        user.email_verified_at = None
    if "mobile_e164" in changes and changes["mobile_e164"] != user.mobile_e164:
        user.mobile_verified_at = None
    for field, value in changes.items():
        setattr(user, field, value)
    return _save_user(db, user)


def delete_user(db: Session, user_id: UUID) -> None:
    user = get_user(db, user_id, for_update=True)
    user.full_name = "Deleted user"
    user.email = None
    user.email_verified_at = None
    user.mobile_e164 = None
    user.mobile_verified_at = None
    user.password_hash = None
    user.password_updated_at = None
    user.avatar_file_id = None
    user.status = "deactivated"
    user.deleted_at = datetime.now(timezone.utc)
    db.commit()


def _save_user(db: Session, user: User) -> UserRead:
    try:
        db.flush()
        result = UserRead.model_validate(user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        sqlite_duplicate = isinstance(exc.orig, SQLiteIntegrityError) and str(
            exc.orig
        ).startswith("UNIQUE constraint failed: users.")
        if getattr(exc.orig, "sqlstate", None) == "23505" or sqlite_duplicate:
            raise UserConflict("Email or mobile number is already in use") from exc
        raise
    return result
