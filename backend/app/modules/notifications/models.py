"""schema.sql §16: notification types, per-user notifications, preferences and SMS/email deliveries.

These SQLAlchemy classes describe the tables (columns, keys, indexes). The tables themselves are
created by migrations; a new column must be added in BOTH a migration and here.
Most queries in service.py use raw SQL on the same tables (gig.notifications etc.).

    notification_types        the list of kinds (e.g. "hired"), with their email defaults
    notifications             one row per message in someone's bell
    notification_preferences  a user's own email on/off choice per type
    notification_deliveries   queued emails/SMS, sent by delivery.py
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.jobs.models import Job
    from app.modules.users.models import User


class NotificationType(Base):
    """A kind of notification. Seeded by migrations, never changed by users."""

    __tablename__ = "notification_types"
    __table_args__ = (CheckConstraint("category IN ('job','money','account','safety','chat','review')"),)

    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    category: Mapped[str] = mapped_column(String(16))
    mandatory: Mapped[bool] = mapped_column(Boolean)  # true: always emailed, the user cannot opt out
    default_sms: Mapped[bool] = mapped_column(Boolean)
    default_email: Mapped[bool] = mapped_column(Boolean)


class Notification(Base):
    """One notification in one user's bell."""

    # entity_type/entity_id are polymorphic and have no foreign key in schema.sql.
    __tablename__ = "notifications"
    __table_args__ = (
        # Indexes make the common queries fast: my feed, my unread count, notifications of a task.
        Index("notifications_feed", "user_id", text("created_at DESC")),
        Index("notifications_unread", "user_id", postgresql_where=text("read_at IS NULL")),
        Index("notifications_by_job", "job_id", postgresql_where=text("job_id IS NOT NULL")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    type_code: Mapped[str] = mapped_column(String(40), ForeignKey("notification_types.code"))
    job_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id"))  # the task it is about, if any
    entity_type: Mapped[str | None] = mapped_column(String(20))
    entity_id: Mapped[UUID | None] = mapped_column(Uuid)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))
    dedupe_key: Mapped[str | None] = mapped_column(String(160), unique=True)  # unique: stops duplicates
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # null means unread
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    # Added by migration 0019. server_default: the database fills in false for new rows.
    is_pinned: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))

    # relationship() lets Python code follow a key, e.g. notification.job.title. No extra column.
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    type: Mapped[NotificationType] = relationship(foreign_keys=[type_code])
    job: Mapped[Job | None] = relationship(foreign_keys=[job_id])


class NotificationPreference(Base):
    """A user's choice for one type and channel. No row means "use the type's default"."""

    __tablename__ = "notification_preferences"
    __table_args__ = (CheckConstraint("channel IN ('in_app','sms','email')"),)

    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"), primary_key=True)
    type_code: Mapped[str] = mapped_column(String(40), ForeignKey("notification_types.code"), primary_key=True)
    channel: Mapped[str] = mapped_column(String(6), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    type: Mapped[NotificationType] = relationship(foreign_keys=[type_code])


class NotificationDelivery(Base):
    """One email or SMS waiting to be sent, or the result of sending it (see delivery.py)."""

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        CheckConstraint("channel IN ('sms','email')"),
        CheckConstraint("status IN ('pending','sent','failed','skipped')"),
        UniqueConstraint("notification_id", "channel"),
        Index("notification_deliveries_pending", "id", postgresql_where=text("status = 'pending'")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    notification_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("notifications.id"))
    channel: Mapped[str] = mapped_column(String(6))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    provider_ref: Mapped[str | None] = mapped_column(String(128))
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    last_error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    notification: Mapped[Notification] = relationship(foreign_keys=[notification_id])
