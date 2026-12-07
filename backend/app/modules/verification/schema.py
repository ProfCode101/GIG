from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool


class AnalyzedCard(BaseModel):
    submission_id: UUID
    nid_number: str
    full_name: str | None
    date_of_birth: str | None
    ocr_text: str
    mother_name: str | None = None
    father_name: str | None = None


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


class VerificationStatus(BaseModel):
    submission_id: UUID | None
    phone_verified: bool
    nid_status: Literal["not_submitted", "ocr_only"]
    face_matched: bool | None
    liveliness_passed: bool | None
    demo_verified: bool
    account_verified: bool
