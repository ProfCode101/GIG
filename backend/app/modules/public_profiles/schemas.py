"""What a public profile page shows. Only public facts: no email, phone or NID.

PublicProfile (at the bottom) is the whole page; the classes above it are its parts.
The frontend copy of these shapes is frontend/src/features/public-profile/types.ts.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

# Literal: only these two values are accepted; anything else in ?role= gives 422.
Role = Literal["worker", "client"]


class Skill(BaseModel):
    id: int
    name: str


class RatingSummary(BaseModel):
    average: float | None  # None until the first review
    count: int
    # how many reviews gave 5, 4, 3, 2 and 1 stars
    stars: dict[int, int]


class Stat(BaseModel):
    """One number box on the profile, e.g. label "On-time delivery", value "92%"."""

    label: str
    value: str


class PortfolioItem(BaseModel):
    id: UUID
    title: str
    description: str | None
    category: str | None
    link: str | None


class CompletedTask(BaseModel):
    """A finished task (payment released) shown in the work history."""

    job_id: UUID
    title: str
    category: str | None
    amount_taka: int
    completed_at: datetime | None


class PublicReview(BaseModel):
    """One visible review on the profile."""

    id: UUID
    rating: int
    comment: str | None
    tags: list[str]
    reviewer_name: str  # "Rahim U.", never the full name
    job_title: str
    posted_at: datetime
    reply: str | None  # the reviewed person's one reply, shown under the review
    replied_at: datetime | None


class ReviewPage(BaseModel):
    """A page of reviews; total tells the frontend whether "Show all" is needed."""

    items: list[PublicReview]
    total: int
    limit: int
    offset: int


class PublicProfile(BaseModel):
    """Everything the profile page needs, returned by GET /public-profiles/{user_id}."""

    user_id: UUID
    full_name: str
    role: Role  # which side of the account this page shows
    roles: list[Role]  # every side the account has, for the "as a worker / as a client" switch
    verified: bool
    member_since: datetime
    location: str | None
    bio: str
    skills: list[Skill]
    rating: RatingSummary
    stats: list[Stat]
    portfolio: list[PortfolioItem]
    completed_tasks: list[CompletedTask]
    completed_total: int
    reviews: ReviewPage
    is_me: bool  # the viewer is looking at their own profile
