"""schema.sql §3: platform settings and their append-only history."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class PlatformSetting(Base):
    __tablename__ = "platform_settings"
    __table_args__ = (
        CheckConstraint("origin IN ('owner_decision','industry_default')"),
        CheckConstraint("(value_int IS NULL) <> (value_text IS NULL)", name="platform_settings_check"),
    )

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value_int: Mapped[int | None] = mapped_column(BigInteger)
    value_text: Mapped[str | None] = mapped_column(Text)
    origin: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))

    updater: Mapped[User | None] = relationship(foreign_keys=[updated_by])


class PlatformSettingHistory(Base):
    # key and changed_by carry no foreign key in schema.sql, so there are no relationships here.
    __tablename__ = "platform_settings_history"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    key: Mapped[str] = mapped_column(String(60))
    old_int: Mapped[int | None] = mapped_column(BigInteger)
    new_int: Mapped[int | None] = mapped_column(BigInteger)
    old_text: Mapped[str | None] = mapped_column(Text)
    new_text: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[UUID | None] = mapped_column(Uuid)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
