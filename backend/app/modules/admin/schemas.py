"""Request and response shapes for the admin verification review."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.modules.auth.schemas import Email, FullName, NewPassword  # same rules as member sign-up

QueueStatus = Literal["pending", "not_submitted", "rejected", "verified"]
RejectionReason = Literal[
    "blurry_document", "face_mismatch", "document_expired", "name_mismatch", "suspected_fraud", "other"
]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class LatestRequest(BaseModel):
    """The user's most recent document submission."""

    id: UUID
    status: Literal["pending", "verified", "rejected"]
    submitted_at: datetime
    reviewed_at: datetime | None
    rejection_reason_code: RejectionReason | None
    rejection_note: str | None


class MyAccess(BaseModel):
    """Who am I for the admin panel and the sign-in redirect."""

    is_admin: bool
    verification_status: Literal["not_submitted", "pending", "verified", "rejected"]
    latest_request: LatestRequest | None


class QueueItem(BaseModel):
    user_id: UUID
    full_name: str
    email: str | None
    phone: str | None
    roles: list[str]
    registered_at: datetime
    verification_status: QueueStatus
    request_id: UUID | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    face_match_score: float | None
    face_match_result: str | None
    flag_duplicate: bool
    rejection_reason_code: RejectionReason | None


class QueueOut(BaseModel):
    items: list[QueueItem]
    total: int
    limit: int
    offset: int
    counts: dict[QueueStatus, int]


class NidDetails(BaseModel):
    """What the user confirmed from their NID, to compare against the photo."""

    nid_number: str
    full_name: str
    date_of_birth: date | None
    father_name: str | None
    mother_name: str | None


class RequestDetail(QueueItem):
    account_status: str
    email_verified_at: datetime | None
    rejection_note: str | None
    earlier_submissions: int
    duplicate_of_name: str | None
    nid: NidDetails | None
    document_image: str | None  # data: URL, or None when there is no image (not submitted / purged)
    selfie_image: str | None
    can_decide: bool


class AdminRegister(BaseModel):
    """Admin sign-up: any @admin.gig.com email, the admin's own password, and the team's admin code."""

    model_config = ConfigDict(extra="forbid")

    full_name: FullName
    email: Email
    password: NewPassword
    admin_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class AdminCreated(BaseModel):
    email: str


class RejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason_code: RejectionReason
    note: Note | None = None

    @model_validator(mode="after")
    def other_needs_note(self):
        if self.reason_code == "other" and not self.note:
            raise ValueError("Please explain the reason when choosing 'other'")
        return self
