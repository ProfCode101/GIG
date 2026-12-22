"""The worker's dashboard: earnings, active work, applications and reputation in one answer."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Earnings(BaseModel):
    this_month_taka: int
    last_month_taka: int
    change_percent: int | None  # None when last month had no earnings to compare with
    total_taka: int
    pending_in_escrow_taka: int


class MonthEarnings(BaseModel):
    month: str  # "Dec 2026"
    amount_taka: int


class Client(BaseModel):
    user_id: UUID
    full_name: str
    verified: bool


class ActiveWork(BaseModel):
    job_id: UUID
    title: str
    status: str
    is_remote: bool
    area: str | None
    duration_value: int
    duration_unit: str
    secured_taka: int
    due_at: datetime | None
    client: Client


class Application(BaseModel):
    id: UUID
    job_id: UUID
    title: str
    is_remote: bool
    area: str | None
    duration_value: int
    duration_unit: str
    bid_taka: int
    status: str
    rejection_reason: str | None
    applied_at: datetime


class ProfileCard(BaseModel):
    user_id: UUID
    full_name: str
    verified: bool
    location: str | None
    completeness_percent: int
    missing: list[str]


class Reputation(BaseModel):
    rating_average: float | None
    rating_count: int
    completed_projects: int
    on_time_delivery: str


class WorkerDashboard(BaseModel):
    earnings: Earnings
    earnings_by_month: list[MonthEarnings]
    active_work: list[ActiveWork]
    next_delivery_at: datetime | None
    applications: list[Application]
    pending_applications: int
    profile: ProfileCard
    reputation: Reputation
