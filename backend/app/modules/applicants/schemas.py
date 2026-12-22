"""A client's jobs, the people who applied to one of them, and hiring one."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class HiredWorker(BaseModel):
    user_id: UUID
    full_name: str


class MyJob(BaseModel):
    id: UUID
    title: str
    status: str
    category: str | None
    budget_taka: int
    duration_value: int
    duration_unit: str
    is_remote: bool
    area: str | None
    posted_at: datetime
    hire_by_at: datetime
    pending_applicants: int
    total_applicants: int
    hired_worker: HiredWorker | None
    moderation_status: str | None


class MyJobList(BaseModel):
    items: list[MyJob]
    total: int


class Applicant(BaseModel):
    proposal_id: UUID
    status: str  # pending, accepted, rejected
    rejection_reason: str | None
    worker_id: UUID
    full_name: str
    verified: bool
    rating_average: float | None
    rating_count: int
    completed_tasks: int
    skills: list[str]
    message: str
    price_taka: int
    delivery_value: int
    delivery_unit: str
    applied_at: datetime
    can_hire: bool


class JobApplicants(BaseModel):
    job: MyJob
    can_hire: bool  # the job itself is open for hiring right now
    hiring_closed_reason: str | None
    applicants: list[Applicant]


class HireResult(JobApplicants):
    notified: int  # how many applicants were told the outcome
