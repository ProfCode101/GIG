"""schema.sql §14: reports to GIG, the disputes some of them open, and dispute evidence."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.files.models import File
    from app.modules.jobs.models import Job
    from app.modules.payments.models import Escrow
    from app.modules.users.models import User


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("reporter_role IN ('client','worker')"),
        CheckConstraint(
            "category IN ('work_not_done','work_quality','late_or_stalled','payment_issue',"
            "'harassment','safety','off_platform_request','other')"
        ),
        CheckConstraint("char_length(btrim(description)) BETWEEN 1 AND 5000"),
        CheckConstraint("status IN ('waiting_for_admin','resolved','dismissed')"),
        ForeignKeyConstraint(
            ["job_id", "client_user_id", "worker_user_id"],
            ["jobs.id", "jobs.client_user_id", "jobs.hired_worker_user_id"],
        ),
        CheckConstraint(
            "opens_dispute = (category IN ('work_not_done','work_quality','late_or_stalled','payment_issue'))", name="reports_check"
        ),
        CheckConstraint("(status = 'waiting_for_admin') = (handled_at IS NULL)", name="reports_check1"),
        CheckConstraint("handled_by IS NULL OR handled_by NOT IN (client_user_id, worker_user_id)", name="reports_check2"),
        Index("reports_open", "created_at", postgresql_where=text("status = 'waiting_for_admin'")),
        Index("reports_by_job", "job_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid)
    client_user_id: Mapped[UUID] = mapped_column(Uuid)
    worker_user_id: Mapped[UUID] = mapped_column(Uuid)
    reporter_role: Mapped[str] = mapped_column(String(8))
    category: Mapped[str] = mapped_column(String(24))
    opens_dispute: Mapped[bool] = mapped_column(Boolean)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), server_default=text("'waiting_for_admin'"))
    handled_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    handling_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    # Assigning a Job fills job_id, client_user_id and worker_user_id (= the job's hired worker).
    job: Mapped[Job] = relationship(foreign_keys="[Report.job_id, Report.client_user_id, Report.worker_user_id]")
    handler: Mapped[User | None] = relationship(foreign_keys=[handled_by])


class ReportFile(Base):
    __tablename__ = "report_files"

    report_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("reports.id"), primary_key=True)
    file_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("files.id"), primary_key=True, unique=True)

    report: Mapped[Report] = relationship(foreign_keys=[report_id])
    file: Mapped[File] = relationship(foreign_keys=[file_id])


class Dispute(Base):
    __tablename__ = "disputes"
    __table_args__ = (
        CheckConstraint("opened_by_role IN ('client','worker')"),
        CheckConstraint("opened_from_job_status IN ('in_progress','completed')"),
        CheckConstraint("status IN ('waiting_for_admin','resolved')"),
        CheckConstraint("resolution IN ('full_refund','full_release')"),
        CheckConstraint("held_at_resolution_poisha > 0"),
        CheckConstraint("decide_by_at >= respond_by_at", name="disputes_check"),
        CheckConstraint("(status = 'resolved') = (resolution IS NOT NULL)", name="disputes_check1"),
        CheckConstraint(
            "(status = 'resolved') = (resolved_at IS NOT NULL AND resolved_by_user_id IS NOT NULL"
            " AND held_at_resolution_poisha IS NOT NULL"
            " AND char_length(btrim(decision_reason)) > 0)", name="disputes_check2"
        ),
        Index("disputes_open", "decide_by_at", postgresql_where=text("status = 'waiting_for_admin'")),
        Index("disputes_by_escrow", "escrow_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id"), unique=True)
    escrow_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("escrows.id"))
    report_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("reports.id"), unique=True)
    opened_by_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    opened_by_role: Mapped[str] = mapped_column(String(8))
    opened_from_job_status: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'waiting_for_admin'"))
    respond_by_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decide_by_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolution: Mapped[str | None] = mapped_column(String(12))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    held_at_resolution_poisha: Mapped[int | None] = mapped_column(BigInteger)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    job: Mapped[Job] = relationship(foreign_keys=[job_id])
    escrow: Mapped[Escrow] = relationship(foreign_keys=[escrow_id])
    report: Mapped[Report] = relationship(foreign_keys=[report_id])
    opened_by_user: Mapped[User] = relationship(foreign_keys=[opened_by_user_id])
    resolved_by_user: Mapped[User | None] = relationship(foreign_keys=[resolved_by_user_id])


class DisputeEvidence(Base):
    __tablename__ = "dispute_evidence"
    __table_args__ = (
        CheckConstraint("submitted_role IN ('client','worker','admin')"),
        CheckConstraint("char_length(note) <= 5000"),
        CheckConstraint("note IS NOT NULL OR file_id IS NOT NULL", name="dispute_evidence_check"),
        Index("dispute_evidence_by_dispute", "dispute_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    dispute_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("disputes.id"))
    submitted_by: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    submitted_role: Mapped[str] = mapped_column(String(8))
    note: Mapped[str | None] = mapped_column(Text)
    file_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("files.id"), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    dispute: Mapped[Dispute] = relationship(foreign_keys=[dispute_id])
    submitter: Mapped[User] = relationship(foreign_keys=[submitted_by])
    file: Mapped[File | None] = relationship(foreign_keys=[file_id])
