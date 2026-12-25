from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ReportReason = Literal["harassment", "scam", "fake_profile", "inappropriate_content", "other"]
ReportStatus = Literal["open", "resolved", "dismissed"]
ActivityGroup = Literal["client", "worker", "payments", "reviews", "safety", "account"]


# ---------- members ----------


class SharedJob(BaseModel):
    job_id: UUID
    title: str


class Relationship(BaseModel):
    """What the profile's ⋮ menu needs: have I blocked them, do I already have an open report on them,
    and which tasks connect us (for the report form's optional 'related task')."""

    blocked_by_me: bool
    blocked_me: bool
    open_report: bool
    shared_jobs: list[SharedJob] = []


class BlockedUser(BaseModel):
    user_id: UUID
    full_name: str
    blocked_at: datetime


class BlockList(BaseModel):
    items: list[BlockedUser]


class ReportCreate(BaseModel):
    reported_user_id: UUID
    reason: ReportReason
    details: str = Field(min_length=10, max_length=2000)
    job_id: UUID | None = None


class ReportCreated(BaseModel):
    id: UUID
    status: ReportStatus
    created_at: datetime


class ActivityItem(BaseModel):
    at: datetime
    kind: str
    group: ActivityGroup
    title: str
    detail: str | None = None
    amount_taka: int | None = None
    link: str | None = None


class ActivityPage(BaseModel):
    items: list[ActivityItem]
    total: int
    limit: int
    offset: int
    counts: dict[str, int]


# ---------- admins ----------


class Person(BaseModel):
    user_id: UUID
    full_name: str
    email: str | None
    account_status: str


class ReportedMessage(BaseModel):
    id: UUID
    body: str | None
    sent_at: datetime
    hidden: bool


class AdminReport(BaseModel):
    id: UUID
    reason: ReportReason
    details: str
    status: ReportStatus
    created_at: datetime
    reporter: Person
    reported: Person
    reports_against_reported: int
    job_id: UUID | None
    job_title: str | None
    handled_at: datetime | None
    handled_by_name: str | None
    handling_note: str | None
    source: Literal["profile", "chat"] = "profile"  # where the member reported from
    message: ReportedMessage | None = None  # the chat message the report is about, if any


class AdminReportList(BaseModel):
    items: list[AdminReport]
    total: int
    counts: dict[str, int]


class ReportDecision(BaseModel):
    decision: Literal["resolved", "dismissed"]
    note: str = Field(min_length=3, max_length=2000)


class AdminUser(BaseModel):
    user_id: UUID
    full_name: str
    email: str | None
    phone: str | None
    account_status: str
    verification_status: str
    roles: list[str]
    registered_at: datetime
    open_reports: int
    is_admin: bool
    suspension_reason: str | None
    suspended_at: datetime | None


class AdminUserList(BaseModel):
    items: list[AdminUser]
    total: int
    counts: dict[str, int]


class SuspendRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=500)
    report_id: UUID | None = None
