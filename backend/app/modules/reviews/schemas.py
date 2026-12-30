"""Request and response shapes for reviews.

ReviewCreate is the only request body; the rest are responses. Pydantic checks requests before
service.py runs, so bad input gets 422 with a message saying which field is wrong.
"""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Role = Literal["worker", "client"]
# Reusable field types: spaces at the ends are removed, then the length is checked.
Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
TagCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


class ReviewCreate(BaseModel):
    """What a client or worker sends to review the other person after a task."""

    model_config = ConfigDict(extra="forbid")  # unknown fields (e.g. "reviewer_id") give 422

    job_id: UUID
    rating: int = Field(ge=1, le=5)
    comment: Comment | None = None
    tags: list[TagCode] = Field(default_factory=list, max_length=6)

    @field_validator("comment")
    @classmethod
    def empty_comment_means_none(cls, value: str | None) -> str | None:
        # A comment of only spaces becomes "" after stripping; store it as no comment.
        return value or None

    @field_validator("tags")
    @classmethod
    def remove_repeated_tags(cls, value: list[str]) -> list[str]:
        # The same tag twice would break the database's primary key, so keep each tag once.
        return list(dict.fromkeys(value))


class ReviewTagOut(BaseModel):
    """One tag the reviewer can tick. is_positive decides its colour in the form."""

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
    """Read from the profile table, where a database trigger keeps the numbers up to date."""

    rating_count: int
    rating_avg: float | None
    distribution: dict[int, int]  # stars (1 to 5) -> how many reviews


class UserReviewsOut(BaseModel):
    """GET /reviews/users/{user_id}: someone's rating summary and a page of their reviews."""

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
    """A finished task that I still have to review (the "Pending reviews" list)."""

    job_id: UUID
    job_title: str
    my_role: Role
    counterpart_name: str | None
    released_at: datetime


class PendingReviewListOut(BaseModel):
    items: list[PendingReviewOut]

ReplyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]

class ReplyCreate(BaseModel):
    """The PATCH /reviews/{id}/reply body."""

    model_config = ConfigDict(extra="forbid")
    reply: ReplyText  # empty or over 500 characters gives 422 


class ReplyOut(BaseModel):
    id: UUID
    reply: str
    replied_at: datetime