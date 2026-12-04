"""schema.sql §9: proposals (applications to jobs) and the proposal status machine."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.jobs.models import Job
    from app.modules.profiles.models import GigWorkerProfile
    from app.modules.users.models import User


class Proposal(Base):
    __tablename__ = "proposals"
    __table_args__ = (
        CheckConstraint("char_length(btrim(cover_letter)) BETWEEN 1 AND 5000"),
        CheckConstraint("bid_poisha > 0 AND bid_poisha % 100 = 0"),
        CheckConstraint("delivery_value > 0"),
        CheckConstraint("delivery_unit IN ('hours','days','weeks','months')"),
        CheckConstraint("status IN ('pending','withdrawn','accepted','rejected')"),
        CheckConstraint(
            "rejection_reason IN ('another_worker_hired','job_closed','client_declined','worker_ineligible')"
        ),
        ForeignKeyConstraint(
            ["job_id", "client_user_id", "job_budget_poisha"],
            ["jobs.id", "jobs.client_user_id", "jobs.budget_poisha"],
        ),
        CheckConstraint("worker_user_id <> client_user_id", name="proposals_check"),
        CheckConstraint("bid_poisha <= job_budget_poisha", name="proposals_check1"),
        CheckConstraint("(status = 'rejected') = (rejection_reason IS NOT NULL)", name="proposals_check2"),
        CheckConstraint(
            "status <> 'pending'   OR (accepted_at IS NULL AND withdrawn_at IS NULL AND rejected_at IS NULL)", name="proposals_check3"
        ),
        CheckConstraint(
            "status <> 'accepted'  OR (accepted_at IS NOT NULL AND withdrawn_at IS NULL AND rejected_at IS NULL)", name="proposals_check4"
        ),
        CheckConstraint(
            "status <> 'withdrawn' OR (withdrawn_at IS NOT NULL AND accepted_at IS NULL AND rejected_at IS NULL)", name="proposals_check5"
        ),
        CheckConstraint(
            "status <> 'rejected'  OR (rejected_at IS NOT NULL AND accepted_at IS NULL AND withdrawn_at IS NULL)", name="proposals_check6"
        ),
        UniqueConstraint("id", "job_id", "worker_user_id", "status"),
        Index(
            "proposals_one_active_per_worker",
            "job_id",
            "worker_user_id",
            unique=True,
            postgresql_where=text("status IN ('pending','accepted')"),
        ),
        Index("proposals_one_accepted_per_job", "job_id", unique=True, postgresql_where=text("status = 'accepted'")),
        Index("proposals_by_job", "job_id", "status", text("created_at DESC")),
        Index("proposals_by_worker", "worker_user_id", text("created_at DESC")),
        Index(
            "proposals_pending_by_worker",
            "worker_user_id",
            text("created_at DESC"),
            postgresql_where=text("status = 'pending'"),
        ),
        Index("proposals_by_client", "client_user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid)
    client_user_id: Mapped[UUID] = mapped_column(Uuid)
    job_budget_poisha: Mapped[int] = mapped_column(BigInteger)
    worker_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("gig_worker_profiles.user_id"))
    cover_letter: Mapped[str] = mapped_column(Text)
    bid_poisha: Mapped[int] = mapped_column(BigInteger)
    delivery_value: Mapped[int] = mapped_column(Integer)
    delivery_unit: Mapped[str] = mapped_column(String(6))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    rejection_reason: Mapped[str | None] = mapped_column(String(24))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    # Assigning a Job fills job_id, client_user_id and job_budget_poisha from it.
    job: Mapped[Job] = relationship(foreign_keys="[Proposal.job_id, Proposal.client_user_id, Proposal.job_budget_poisha]")
    worker: Mapped[GigWorkerProfile] = relationship(foreign_keys=[worker_user_id])


class ProposalStatusTransition(Base):
    __tablename__ = "proposal_status_transitions"
    __table_args__ = (CheckConstraint("actor_role IN ('client','worker','admin','system')"),)

    from_status: Mapped[str] = mapped_column(String(10), primary_key=True)
    to_status: Mapped[str] = mapped_column(String(10), primary_key=True)
    actor_role: Mapped[str] = mapped_column(String(8), primary_key=True)


class ProposalStatusHistory(Base):
    __tablename__ = "proposal_status_history"
    __table_args__ = (
        CheckConstraint("actor_role IN ('client','worker','admin','system')"),
        CheckConstraint("(actor_role = 'system') = (actor_user_id IS NULL)", name="proposal_status_history_check"),
        Index("proposal_status_history_by_proposal", "proposal_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    proposal_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("proposals.id"))
    from_status: Mapped[str | None] = mapped_column(String(10))
    to_status: Mapped[str] = mapped_column(String(10))
    actor_role: Mapped[str] = mapped_column(String(8))
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reason: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    proposal: Mapped[Proposal] = relationship(foreign_keys=[proposal_id])
    actor_user: Mapped[User | None] = relationship(foreign_keys=[actor_user_id])
