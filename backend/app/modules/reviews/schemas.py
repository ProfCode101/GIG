"""Request and response shapes for reviews."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Role = Literal["worker", "client"]
Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
TagCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


class ReviewCreate(BaseModel):
    """What a client or worker sends to review the other person after a task."""

    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    rating: int = Field(ge=1, le=5)
    comment: Comment | None = None
    tags: list[TagCode] = Field(default_factory=list, max_length=6)

    @field_validator("comment")
    @classmethod
    def empty_comment_means_none(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("tags")
    @classmethod
    def remove_repeated_tags(cls, value: list[str]) -> list[str]:
        # The same tag twice would break the database's primary key, so keep each tag once.
        return list(dict.fromkeys(value))


class ReviewTagOut(BaseModel):
    code: str
    label: str
    is_positive: bool


class ReviewTagListOut(BaseModel):
    items: list[ReviewTagOut]


class ReviewOut(BaseModel):
    """A review that I wrote. I can always see it, even before it is revealed."""

    id: UUID
    job_id: UUID
    rating: int
    comment: str | None
    tags: list[str]
    created_at: datetime
    visible_at: datetime | None
    is_visible: bool  # False while we wait for the other person (double-blind)


class PublicReviewOut(BaseModel):
    """A review that anybody signed in can read on a profile."""

    id: UUID
    reviewer_name: str
    rating: int
    comment: str | None
    tags: list[str]
    posted_at: datetime


class RatingSummary(BaseModel):
    rating_count: int
    rating_avg: float | None
    distribution: dict[int, int]  # stars (1 to 5) -> how many reviews


class UserReviewsOut(BaseModel):
    user_id: UUID
    role: Role
    summary: RatingSummary
    items: list[PublicReviewOut]
    total: int
    limit: int
    offset: int


class JobReviewState(BaseModel):
    """Everything the review screen of one task needs."""

    job_id: UUID
    job_title: str
    job_status: str
    my_role: Role
    counterpart_user_id: UUID | None
    counterpart_name: str | None
    can_review: bool
    reason: str | None  # why I cannot review right now
    review_deadline: datetime | None  # reviews close at this time (14 days after the payment is released)
    they_reviewed: bool  # the other person has reviewed me (its text stays hidden until it is revealed)
    my_review: ReviewOut | None
    their_review: PublicReviewOut | None  # only filled once both reviews are revealed


class PendingReviewOut(BaseModel):
    job_id: UUID
    job_title: str
    my_role: Role
    counterpart_name: str | None
    released_at: datetime


class PendingReviewListOut(BaseModel):
    items: list[PendingReviewOut]