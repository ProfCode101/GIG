"""schema.sql §8: jobs, their address/skills/attachments, and the job status machine."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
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
    Integer,
    Numeric,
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
    from app.modules.catalog.models import Category, Skill
    from app.modules.files.models import File
    from app.modules.locations.models import Area, District
    from app.modules.profiles.models import ClientProfile, GigWorkerProfile
    from app.modules.proposals.models import Proposal
    from app.modules.users.models import User

POISHA_PER_TAKA = 100

BROWSABLE = "status = 'funded' AND deleted_at IS NULL"


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("moderation_status IN ('good','suspicious','bad')", name="jobs_moderation_status"),
        CheckConstraint("moderation_state IN ('not_requested','pending','processing','completed','failed')", name="jobs_moderation_state"),
        CheckConstraint("moderation_attempts >= 0", name="jobs_moderation_attempts"),
        Index("jobs_moderation_queue", "moderation_state", "moderation_started_at"),
        CheckConstraint("char_length(btrim(title)) > 0"),
        CheckConstraint("char_length(btrim(description)) BETWEEN 1 AND 5000"),
        CheckConstraint("budget_poisha > 0 AND budget_poisha % 100 = 0"),
        CheckConstraint("duration_value > 0"),
        CheckConstraint("duration_unit IN ('hours','days','weeks','months')"),
        CheckConstraint(
            "status IN "
            "('posted','funded','assigned','in_progress','completed','payment_released','disputed','cancelled')"
        ),
        CheckConstraint(
            "cancellation_reason IN ('client_cancelled','unpaid_expired','hire_window_expired','worker_no_show',"
            "'dispute_resolved','admin_cancelled')"
        ),
        CheckConstraint("hired_proposal_status = 'accepted'"),
        CheckConstraint("due_window_seconds > 0"),
        CheckConstraint("deadline_at > created_at", name="jobs_check"),
        CheckConstraint("hire_by_at > deadline_at", name="jobs_check1"),
        CheckConstraint(
            "(is_remote AND division_id IS NULL AND district_id IS NULL AND area_id IS NULL)"
            " OR (NOT is_remote AND division_id IS NOT NULL AND district_id IS NOT NULL AND area_id IS NOT NULL)", name="jobs_check2"
        ),
        ForeignKeyConstraint(["area_id", "district_id"], ["areas.id", "areas.district_id"]),
        ForeignKeyConstraint(["district_id", "division_id"], ["districts.id", "districts.division_id"]),
        CheckConstraint("(status = 'cancelled') = (cancellation_reason IS NOT NULL)", name="jobs_check3"),
        CheckConstraint(
            "(hired_proposal_id IS NULL) = (hired_worker_user_id IS NULL)"
            " AND (hired_proposal_id IS NULL) = (hired_proposal_status IS NULL)"
            " AND (hired_proposal_id IS NULL) = (hired_at IS NULL)", name="jobs_check4"
        ),
        CheckConstraint(
            "(status IN ('posted','funded') AND hired_proposal_id IS NULL)"
            " OR (status IN ('assigned','in_progress','completed','payment_released','disputed')"
            " AND hired_proposal_id IS NOT NULL)"
            " OR status = 'cancelled'", name="jobs_check5"
        ),
        CheckConstraint("auto_release_at IS NULL OR status = 'completed'", name="jobs_check6"),
        CheckConstraint("(due_at IS NULL) = (due_window_seconds IS NULL)", name="jobs_check7"),
        CheckConstraint("start_by_at IS NULL OR start_by_at > hired_at", name="jobs_check8"),
        UniqueConstraint("id", "client_user_id"),
        UniqueConstraint("id", "client_user_id", "budget_poisha"),
        UniqueConstraint("id", "hired_worker_user_id"),
        UniqueConstraint("id", "client_user_id", "hired_worker_user_id"),
        # Added by ALTER TABLE after proposals exists (jobs <-> proposals cycle).
        ForeignKeyConstraint(
            ["hired_proposal_id", "id", "hired_worker_user_id", "hired_proposal_status"],
            ["proposals.id", "proposals.job_id", "proposals.worker_user_id", "proposals.status"],
            name="jobs_hired_proposal_fk",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        # §19 browse/sweep indexes
        Index("jobs_browse_category", "category_id", text("created_at DESC"), postgresql_where=text(BROWSABLE)),
        Index("jobs_browse_cat_budget", "category_id", "budget_poisha", postgresql_where=text(BROWSABLE)),
        Index("jobs_browse_deadline", "deadline_at", postgresql_where=text(BROWSABLE)),
        Index(
            "jobs_browse_area", "area_id", "category_id", text("created_at DESC"), postgresql_where=text(BROWSABLE)
        ),
        Index(
            "jobs_browse_district",
            "district_id",
            "category_id",
            text("created_at DESC"),
            postgresql_where=text(BROWSABLE),
        ),
        Index("jobs_browse_division", "division_id", text("created_at DESC"), postgresql_where=text(BROWSABLE)),
        Index(
            "jobs_browse_remote",
            "category_id",
            text("created_at DESC"),
            postgresql_where=text("is_remote AND status = 'funded' AND deleted_at IS NULL"),
        ),
        Index(
            "jobs_browse_fts",
            text("to_tsvector('simple', title || ' ' || description)"),
            postgresql_using="gin",
            postgresql_where=text(BROWSABLE),
        ),
        Index("jobs_by_client", "client_user_id", text("created_at DESC")),
        Index(
            "jobs_by_hired_worker",
            "hired_worker_user_id",
            "status",
            postgresql_where=text("hired_worker_user_id IS NOT NULL"),
        ),
        Index("jobs_by_status", "status", "status_changed_at"),
        Index("jobs_unpaid_expiry", "unpaid_expires_at", postgresql_where=text("status = 'posted'")),
        Index("jobs_hire_window_expiry", "hire_by_at", postgresql_where=text("status = 'funded'")),
        Index("jobs_no_show_due", "start_by_at", postgresql_where=text("status = 'assigned'")),
        Index("jobs_auto_release_due", "auto_release_at", postgresql_where=text("status = 'completed'")),
    )

    moderation_status: Mapped[str | None] = mapped_column(String(10))
    moderation_state: Mapped[str] = mapped_column(String(16), server_default=text("'not_requested'"))
    moderation_reason: Mapped[str | None] = mapped_column(Text)
    moderation_error: Mapped[str | None] = mapped_column(String(80))
    moderation_model: Mapped[str | None] = mapped_column(String(100))
    moderation_attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    moderation_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    client_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("client_profiles.user_id", ondelete="RESTRICT"))
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("categories.id"))
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    budget_poisha: Mapped[int] = mapped_column(BigInteger)
    duration_value: Mapped[int] = mapped_column(Integer)
    duration_unit: Mapped[str] = mapped_column(String(6))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    hire_by_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    unpaid_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_remote: Mapped[bool] = mapped_column(Boolean)
    division_id: Mapped[int | None] = mapped_column(SmallInteger)
    district_id: Mapped[int | None] = mapped_column(SmallInteger)
    area_id: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), server_default=text("'posted'"))
    cancellation_reason: Mapped[str | None] = mapped_column(String(24))
    hired_proposal_id: Mapped[UUID | None] = mapped_column(Uuid)
    hired_worker_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("gig_worker_profiles.user_id"))
    hired_proposal_status: Mapped[str | None] = mapped_column(String(8))
    hired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    start_by_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_window_seconds: Mapped[int | None] = mapped_column(BigInteger)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    auto_release_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def budget_tk(self) -> int:
        return self.budget_poisha // POISHA_PER_TAKA

    skill_links: Mapped[list[JobSkill]] = relationship(cascade="all, delete-orphan", back_populates="job")

    @property
    def skill_ids(self) -> list[int]:
        return sorted(link.skill_id for link in self.skill_links)

    client: Mapped[ClientProfile] = relationship(foreign_keys=[client_user_id])
    category: Mapped[Category] = relationship(foreign_keys=[category_id])
    hired_worker: Mapped[GigWorkerProfile | None] = relationship(foreign_keys=[hired_worker_user_id])
    # The three composite FKs below share columns with each other or with hired_worker / the primary key,
    # so they are read-only; set the underlying columns directly.
    area: Mapped[Area | None] = relationship(
        primaryjoin="and_(Job.area_id == Area.id, Job.district_id == Area.district_id)",
        foreign_keys="[Job.area_id, Job.district_id]",
        viewonly=True,
    )
    district: Mapped[District | None] = relationship(
        primaryjoin="and_(Job.district_id == District.id, Job.division_id == District.division_id)",
        foreign_keys="[Job.district_id, Job.division_id]",
        viewonly=True,
    )
    hired_proposal: Mapped[Proposal | None] = relationship(
        primaryjoin=(
            "and_(Job.hired_proposal_id == Proposal.id, Job.id == Proposal.job_id,"
            " Job.hired_worker_user_id == Proposal.worker_user_id,"
            " Job.hired_proposal_status == Proposal.status)"
        ),
        foreign_keys="[Job.hired_proposal_id, Job.id, Job.hired_worker_user_id, Job.hired_proposal_status]",
        viewonly=True,
    )


class JobAddress(Base):
    __tablename__ = "job_addresses"
    __table_args__ = (
        CheckConstraint("char_length(btrim(address_line)) BETWEEN 1 AND 500"),
        CheckConstraint("latitude BETWEEN -90 AND 90"),
        CheckConstraint("longitude BETWEEN -180 AND 180"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="job_addresses_check"),
    )

    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    address_line: Mapped[str] = mapped_column(Text)
    landmark: Mapped[str | None] = mapped_column(String(200))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    job: Mapped[Job] = relationship(foreign_keys=[job_id])


class JobSkill(Base):
    __tablename__ = "job_skills"
    __table_args__ = (Index("job_skills_by_skill", "skill_id", "job_id"),)

    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[int] = mapped_column(Integer, ForeignKey("skills.id"), primary_key=True)

    job: Mapped[Job] = relationship(foreign_keys=[job_id], back_populates="skill_links")
    skill: Mapped[Skill] = relationship(foreign_keys=[skill_id])


class JobAttachment(Base):
    __tablename__ = "job_attachments"

    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    file_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("files.id"), primary_key=True, unique=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    job: Mapped[Job] = relationship(foreign_keys=[job_id])
    file: Mapped[File] = relationship(foreign_keys=[file_id])


class JobStatusTransition(Base):
    __tablename__ = "job_status_transitions"
    __table_args__ = (CheckConstraint("actor_role IN ('client','worker','admin','system')"),)

    from_status: Mapped[str] = mapped_column(String(20), primary_key=True)
    to_status: Mapped[str] = mapped_column(String(20), primary_key=True)
    actor_role: Mapped[str] = mapped_column(String(8), primary_key=True)


class JobStatusHistory(Base):
    __tablename__ = "job_status_history"
    __table_args__ = (
        CheckConstraint("actor_role IN ('client','worker','admin','system')"),
        CheckConstraint("(actor_role = 'system') = (actor_user_id IS NULL)", name="job_status_history_check"),
        Index("job_status_history_by_job", "job_id", "created_at"),
        Index(
            "job_status_history_by_actor",
            "actor_user_id",
            "created_at",
            postgresql_where=text("actor_user_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id"))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    actor_role: Mapped[str] = mapped_column(String(8))
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reason: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    job: Mapped[Job] = relationship(foreign_keys=[job_id])
    actor_user: Mapped[User | None] = relationship(foreign_keys=[actor_user_id])
