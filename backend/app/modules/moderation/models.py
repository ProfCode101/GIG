"""schema.sql §13: content filter rules (contact details / off-platform payment) and the flags they raise."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class ContentFilterRule(Base):
    __tablename__ = "content_filter_rules"
    __table_args__ = (
        CheckConstraint("kind IN ('phone','email','url','payment_handle','keyword')"),
        CheckConstraint(
            "surfaces <@ ARRAY['job_title','job_description','cover_letter','bio',"
            "'portfolio','review','chat']::text[]"
        ),
        CheckConstraint("action IN ('block','flag')"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    name: Mapped[str] = mapped_column(String(60), unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    pattern: Mapped[str] = mapped_column(Text)
    surfaces: Mapped[list[str]] = mapped_column(ARRAY(Text))
    action: Mapped[str] = mapped_column(String(8))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))


class ContentFlag(Base):
    # entity_id is polymorphic (job, proposal, message, ...) and has no foreign key in schema.sql.
    __tablename__ = "content_flags"
    __table_args__ = (
        CheckConstraint("status IN ('open','dismissed','actioned')"),
        Index("content_flags_open", "created_at", postgresql_where=text("status = 'open'")),
        Index("content_flags_by_user", "user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    surface: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[UUID] = mapped_column(Uuid)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    rule_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("content_filter_rules.id"))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'open'"))
    reviewed_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    rule: Mapped[ContentFilterRule] = relationship(foreign_keys=[rule_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])
