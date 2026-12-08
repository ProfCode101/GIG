"""schema.sql §5: client and gig-worker profiles, worker skills and portfolio."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.catalog.models import Category, Skill
    from app.modules.files.models import File
    from app.modules.locations.models import Area
    from app.modules.users.models import User

RATING_AVG_SQL = "CASE WHEN rating_count > 0 THEN round(rating_sum::numeric / rating_count, 2) END"
RATING_CONSISTENT_SQL = (
    "LEAST(rating_1, rating_2, rating_3, rating_4, rating_5) >= 0"
    " AND rating_count = rating_1 + rating_2 + rating_3 + rating_4 + rating_5"
    " AND rating_sum   = rating_1 + 2*rating_2 + 3*rating_3 + 4*rating_4 + 5*rating_5"
)


class ClientProfile(Base):
    __tablename__ = "client_profiles"
    __table_args__ = (
        CheckConstraint("jobs_paid_count >= 0"),
        CheckConstraint(RATING_CONSISTENT_SQL, name="client_rating_consistent"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    default_area_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("areas.id"))
    rating_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_sum: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_1: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_2: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_3: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_4: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_5: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_avg: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), Computed(RATING_AVG_SQL, persisted=True))
    jobs_paid_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    default_area: Mapped[Area | None] = relationship(foreign_keys=[default_area_id])


class GigWorkerProfile(Base):
    __tablename__ = "gig_worker_profiles"
    __table_args__ = (
        CheckConstraint("char_length(bio) <= 2000"),
        CheckConstraint("completed_jobs_count >= 0"),
        CheckConstraint(RATING_CONSISTENT_SQL, name="worker_rating_consistent"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    bio: Mapped[str | None] = mapped_column(Text)
    # Where the worker takes jobs (added in migration 0006; clients use client_profiles.default_area_id)
    service_area_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("areas.id", name="gig_worker_profiles_service_area_fk")
    )
    rating_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_sum: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_1: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_2: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_3: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_4: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_5: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rating_avg: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), Computed(RATING_AVG_SQL, persisted=True))
    completed_jobs_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    service_area: Mapped[Area | None] = relationship(foreign_keys=[service_area_id])


class WorkerSkill(Base):
    __tablename__ = "worker_skills"
    __table_args__ = (Index("worker_skills_by_skill", "skill_id", "worker_user_id"),)

    worker_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("gig_worker_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(Integer, ForeignKey("skills.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    worker: Mapped[GigWorkerProfile] = relationship(foreign_keys=[worker_user_id])
    skill: Mapped[Skill] = relationship(foreign_keys=[skill_id])


class WorkerPortfolioItem(Base):
    __tablename__ = "worker_portfolio_items"
    __table_args__ = (
        CheckConstraint("char_length(btrim(title)) > 0"),
        CheckConstraint("char_length(description) <= 2000"),
        CheckConstraint("external_url LIKE 'https://%'"),
        Index("portfolio_by_worker", "worker_user_id", "sort_order"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    worker_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("gig_worker_profiles.user_id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("categories.id"))
    external_url: Mapped[str | None] = mapped_column(String(2048))
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    worker: Mapped[GigWorkerProfile] = relationship(foreign_keys=[worker_user_id])
    category: Mapped[Category | None] = relationship(foreign_keys=[category_id])


class PortfolioItemFile(Base):
    __tablename__ = "portfolio_item_files"

    portfolio_item_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("worker_portfolio_items.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("files.id"), primary_key=True, unique=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))

    portfolio_item: Mapped[WorkerPortfolioItem] = relationship(foreign_keys=[portfolio_item_id])
    file: Mapped[File] = relationship(foreign_keys=[file_id])
