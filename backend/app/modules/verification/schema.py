from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, PastDate, StrictBool, StringConstraints, field_validator


class AnalyzedCard(BaseModel):
    submission_id: UUID
    nid_number: str
    full_name: str | None
    date_of_birth: str | None
    ocr_text: str
    mother_name: str | None = None
    father_name: str | None = None


NidName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class ConfirmNidInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_id: UUID
    nid_number: Annotated[str, StringConstraints(pattern=r"^(?:[0-9]{10}|[0-9]{13}|[0-9]{17})$")]
    full_name: NidName
    date_of_birth: PastDate
    mother_name: NidName | None = None
    father_name: NidName | None = None

    @field_validator("nid_number", mode="before")
    @classmethod
    def normalize_nid_number(cls, value):
        if isinstance(value, str):
            return "".join(value.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")).replace("-", "").split())
        return value


class ConfirmNidResult(BaseModel):
    submission_id: UUID


class FaceComparison(BaseModel):
    matched: bool
    score: float


class FaceCheck(FaceComparison):
    face_revision: int


class LivelinessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_id: UUID
    face_revision: int
    passed: StrictBool


class LivelinessResult(BaseModel):
    passed: bool


NidStatus = Literal["not_submitted", "ocr_only", "invalid"]
VerificationOutcome = Literal["pending", "failed", "succeeded"]
VerificationFailure = Literal["invalid_nid", "face_mismatch", "liveliness_failed"]


class VerificationStatus(BaseModel):
    submission_id: UUID | None
    email_verified: bool
    nid_status: NidStatus
    nid_confirmed: bool
    face_matched: bool | None
    liveliness_passed: bool | None
    demo_verified: bool
    account_verified: bool
    status: VerificationOutcome
    fail_reasons: list[VerificationFailure]
