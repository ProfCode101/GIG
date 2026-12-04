"""schema.sql §12: work deliveries submitted by the hired worker, and their proof files."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.files.models import File
    from app.modules.jobs.models import Job
    from app.modules.users.models import User


class JobDelivery(Base):
    __tablename__ = "job_deliveries"
    __table_args__ = (
        CheckConstraint("version_no >= 1"),
        CheckConstraint("char_length(note) <= 5000"),
        CheckConstraint("response IN ('pending','approved','auto_approved','revision_requested','disputed')"),
        UniqueConstraint("job_id", "version_no"),
        ForeignKeyConstraint(["job_id", "worker_user_id"], ["jobs.id", "jobs.hired_worker_user_id"]),
        CheckConstraint("(response = 'pending') = (responded_at IS NULL)", name="job_deliveries_check"),
        CheckConstraint("response <> 'revision_requested' OR char_length(btrim(response_note)) > 0", name="job_deliveries_check1"),
        CheckConstraint("response NOT IN ('auto_approved','disputed') OR responded_by IS NULL", name="job_deliveries_check2"),
        Index("job_deliveries_one_pending", "job_id", unique=True, postgresql_where=text("response = 'pending'")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid)
    worker_user_id: Mapped[UUID] = mapped_column(Uuid)
    version_no: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    response: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    response_note: Mapped[str | None] = mapped_column(Text)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responded_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))

    # Assigning a Job fills job_id and worker_user_id (= the job's hired worker).
    job: Mapped[Job] = relationship(foreign_keys="[JobDelivery.job_id, JobDelivery.worker_user_id]")
    responder: Mapped[User | None] = relationship(foreign_keys=[responded_by])


class JobDeliveryFile(Base):
    __tablename__ = "job_delivery_files"

    delivery_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("job_deliveries.id"), primary_key=True)
    file_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("files.id"), primary_key=True, unique=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))

    delivery: Mapped[JobDelivery] = relationship(foreign_keys=[delivery_id])
    file: Mapped[File] = relationship(foreign_keys=[file_id])
