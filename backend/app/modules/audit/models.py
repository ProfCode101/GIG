"""schema.sql §17: append-only audit log."""

from __future__ import annotations

from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class AuditLog(Base):
    # target_type/target_id are polymorphic and have no foreign key in schema.sql.
    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint("actor_role IN ('user','reviewer','admin','system')"),
        Index("audit_log_target", "target_type", "target_id", "created_at"),
        Index("audit_log_actor", "actor_user_id", "created_at"),
        Index("audit_log_action", "action", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    actor_role: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(50))
    target_type: Mapped[str | None] = mapped_column(String(30))
    target_id: Mapped[UUID | None] = mapped_column(Uuid)
    # "metadata" is reserved on declarative classes, so the attribute is metadata_; the column is "metadata".
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, server_default=text("'{}'"))
    ip: Mapped[IPv4Address | IPv6Address | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    actor_user: Mapped[User | None] = relationship(foreign_keys=[actor_user_id])
