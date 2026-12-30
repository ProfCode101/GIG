"""schema.sql §15: two-way, double-blind reviews and their tags.

    review_tags       the tag list, e.g. "on_time" for workers (seeded, not edited by users)
    reviews           one row per review; at most one per task per side (client, worker)
    review_tag_links  which tags a review ticked

Two-way: after a task, the client reviews the worker AND the worker reviews the client.
Double-blind: visible_at stays null (hidden) until both have reviewed or the window ends.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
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
    from app.modules.jobs.models import Job
    from app.modules.users.models import User


class ReviewTag(Base):
    """A tag; the same code can exist for workers and for clients, so the key is (code, for_role)."""

    __tablename__ = "review_tags"
    __table_args__ = (CheckConstraint("for_role IN ('worker','client')"),)

    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    for_role: Mapped[str] = mapped_column(String(8), primary_key=True)
    label_en: Mapped[str] = mapped_column(String(40))
    label_bn: Mapped[str] = mapped_column(String(40))
    is_positive: Mapped[bool] = mapped_column(Boolean)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))


class Review(Base):
    """One review. The constraints below are rules the database itself enforces."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("reviewer_role IN ('client','worker')"),
        CheckConstraint("rating BETWEEN 1 AND 5"),
        CheckConstraint("char_length(comment) <= 1000"),
        UniqueConstraint("job_id", "reviewer_role"),  # each side reviews a task only once
        UniqueConstraint("id", "reviewee_role"),
        ForeignKeyConstraint(
            ["job_id", "client_user_id", "worker_user_id"],
            ["jobs.id", "jobs.client_user_id", "jobs.hired_worker_user_id"],
        ),
        CheckConstraint("(hidden_at IS NULL) = (hidden_by IS NULL)", name="reviews_check"),
        CheckConstraint("hidden_at IS NULL OR char_length(btrim(hidden_reason)) > 0", name="reviews_check1"),
        Index(
            "reviews_public_worker",
            "worker_user_id",
            text("visible_at DESC"),
            postgresql_where=text("reviewee_role = 'worker' AND hidden_at IS NULL"),
        ),
        Index(
            "reviews_public_client",
            "client_user_id",
            text("visible_at DESC"),
            postgresql_where=text("reviewee_role = 'client' AND hidden_at IS NULL"),
        ),
        Index("reviews_reveal_due", "job_id", postgresql_where=text("visible_at IS NULL")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid)
    client_user_id: Mapped[UUID] = mapped_column(Uuid)
    worker_user_id: Mapped[UUID] = mapped_column(Uuid)
    reviewer_role: Mapped[str] = mapped_column(String(8))  # who wrote it: "client" or "worker"
    # Computed by the database: the opposite of reviewer_role (who the review is about).
    reviewee_role: Mapped[str | None] = mapped_column(
        String(8),
        Computed("CASE reviewer_role WHEN 'client' THEN 'worker' ELSE 'client' END", persisted=True),
    )
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text)
    visible_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # null: still double-blind
    # Staff can hide an abusive review; hidden_by and hidden_reason are then required.
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    hidden_reason: Mapped[str | None] = mapped_column(Text)
    reply: Mapped[str | None] = mapped_column(Text)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    # Assigning a Job fills job_id, client_user_id and worker_user_id (= the job's hired worker).
    job: Mapped[Job] = relationship(foreign_keys="[Review.job_id, Review.client_user_id, Review.worker_user_id]")
    hider: Mapped[User | None] = relationship(foreign_keys=[hidden_by])


class ReviewTagLink(Base):
    """One ticked tag of one review. The foreign keys make sure a worker tag is used only on a worker."""

    __tablename__ = "review_tag_links"
    __table_args__ = (
        ForeignKeyConstraint(["review_id", "reviewee_role"], ["reviews.id", "reviews.reviewee_role"]),
        ForeignKeyConstraint(["tag_code", "reviewee_role"], ["review_tags.code", "review_tags.for_role"]),
    )

    review_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    reviewee_role: Mapped[str] = mapped_column(String(8))
    tag_code: Mapped[str] = mapped_column(String(30), primary_key=True)

    # Both composite FKs share reviewee_role, so these are read-only; set the columns directly.
    review: Mapped[Review] = relationship(
        primaryjoin="and_(ReviewTagLink.review_id == Review.id, ReviewTagLink.reviewee_role == Review.reviewee_role)",
        foreign_keys="[ReviewTagLink.review_id, ReviewTagLink.reviewee_role]",
        viewonly=True,
    )
    tag: Mapped[ReviewTag] = relationship(
        primaryjoin="and_(ReviewTagLink.tag_code == ReviewTag.code, ReviewTagLink.reviewee_role == ReviewTag.for_role)",
        foreign_keys="[ReviewTagLink.tag_code, ReviewTagLink.reviewee_role]",
        viewonly=True,
    )
