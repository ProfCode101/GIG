"""schema.sql §2: users and staff roles."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.files.models import File

# Legacy alias still imported by app/modules/users/schemas.py. schema.sql has no users.role column.
UserRole = Literal["client", "worker", "admin"]


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("char_length(btrim(full_name)) > 0"),
        CheckConstraint("email = lower(email)"),
        CheckConstraint(r"mobile_e164 ~ '^\+8801[3-9][0-9]{8}$'"),
        CheckConstraint("failed_login_attempts >= 0"),
        CheckConstraint(
            "status IN ('pending_verification','active','suspended','banned','deactivated')"
        ),
        CheckConstraint("verification_status IN ('not_submitted','pending','verified','rejected')"),
        CheckConstraint("(verification_status = 'verified') = (verified_at IS NOT NULL)", name="users_check"),
        CheckConstraint("deleted_at IS NOT NULL OR (email IS NOT NULL AND mobile_e164 IS NOT NULL)", name="users_check1"),
        CheckConstraint("deleted_at IS NULL OR status = 'deactivated'", name="users_check2"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    mobile_e164: Mapped[str | None] = mapped_column(String(16), unique=True)
    mobile_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    password_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_login_attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(24), server_default=text("'pending_verification'"))
    verification_status: Mapped[str] = mapped_column(String(16), server_default=text("'not_submitted'"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    avatar_file_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("files.id", name="users_avatar_fk", ondelete="SET NULL", use_alter=True),
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # users -> files -> users is a cycle (files.owner_user_id); post_update writes avatar_file_id
    # in a separate UPDATE so a new user and their avatar can be flushed together.
    avatar_file: Mapped[File | None] = relationship(foreign_keys=[avatar_file_id], post_update=True)


class StaffRole(Base):
    __tablename__ = "staff_roles"
    __table_args__ = (CheckConstraint("role IN ('admin','reviewer')"),)

    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(10))
    granted_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    granter: Mapped[User | None] = relationship(foreign_keys=[granted_by])


class StaffRolePermission(Base):
    __tablename__ = "staff_role_permissions"
    __table_args__ = (CheckConstraint("role IN ('admin','reviewer')"),)

    role: Mapped[str] = mapped_column(String(10), primary_key=True)
    permission: Mapped[str] = mapped_column(String(40), primary_key=True)
