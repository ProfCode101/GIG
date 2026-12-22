"""What a public profile page shows. Only public facts: no email, phone or NID."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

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
    label: str
    value: str


class PortfolioItem(BaseModel):
    id: UUID
    title: str
    description: str | None
    category: str | None
    link: str | None


class CompletedTask(BaseModel):
    job_id: UUID
    title: str
    category: str | None
    amount_taka: int
    completed_at: datetime | None


class PublicReview(BaseModel):
    id: UUID
    rating: int
    comment: str | None
    tags: list[str]
    reviewer_name: str  # "Rahim U.", never the full name
    job_title: str
    posted_at: datetime


class ReviewPage(BaseModel):
    items: list[PublicReview]
    total: int
    limit: int
    offset: int


class PublicProfile(BaseModel):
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
    is_me: bool
