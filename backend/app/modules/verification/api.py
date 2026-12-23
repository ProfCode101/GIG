from contextlib import contextmanager
from os import getenv
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile

from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.users.models import User
from app.modules.verification import service
from app.modules.verification import review  # [rabeya] admin review
from app.modules.verification.schema import (
    AnalyzedCard, ConfirmNidInput, ConfirmNidResult, FaceCheck, LivelinessInput, LivelinessResult, VerificationStatus,
)

router = APIRouter(prefix="/verification", tags=["Verification"])


def verification_user(user: CurrentUser) -> User:
    if getenv("VERIFICATION_DEMO_ENABLED") != "1":
        raise HTTPException(404, "Verification demo is disabled")
    return user


VerificationUser = Annotated[User, Depends(verification_user)]
Database = Annotated[Session, Depends(get_db)]


@contextmanager
def verification_errors():
    try:
        yield
    except (service.InvalidImage, service.InvalidDocument) as exc:
        raise HTTPException(422, str(exc)) from exc
    except service.ProcessorUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except service.SubmissionMissing as exc:
        raise HTTPException(404, str(exc)) from exc
    except service.SubmissionConflict as exc:
        raise HTTPException(409, str(exc)) from exc


def read_image(upload: UploadFile) -> bytes:
    payload = upload.file.read(service.MAX_IMAGE_BYTES + 1)
    if len(payload) > service.MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image must be at most 5 MiB")
    if not payload:
        raise HTTPException(422, "Image is empty")
    return payload


@router.post("/analyze", response_model=AnalyzedCard)
def analyze(
    user: VerificationUser, response: Response, image: Annotated[UploadFile, File()],
) -> AnalyzedCard:
    response.headers["Cache-Control"] = "no-store"
    with verification_errors():
        try:
            payload = read_image(image)
            scanned, portrait = service.analyze_card(payload)
        except (service.InvalidImage, service.InvalidDocument):
            service.verification_store.start(user.id, portrait=None)
            raise
        submission_id = service.verification_store.start(user.id, portrait)
        review.stage_document(user.id, submission_id, payload)
    return AnalyzedCard(**scanned, submission_id=submission_id)


@router.post("/confirm_nid", response_model=ConfirmNidResult)
def confirm_nid(data: ConfirmNidInput, user: VerificationUser, db: Database) -> ConfirmNidResult:
    with verification_errors():
        service.verification_store.confirm_nid(db, user.id, data)
    return ConfirmNidResult(submission_id=data.submission_id)


@router.post("/face_check", response_model=FaceCheck)
def face_check(
    user: VerificationUser,
    submission_id: Annotated[UUID, Form()],
    photo: Annotated[UploadFile, File()],
) -> FaceCheck:
    with verification_errors():
        selfie = read_image(photo)
        portrait, revision = service.verification_store.begin_face(user.id, submission_id)
        result = service.compare_faces(portrait, selfie)
        service.verification_store.save_face(user.id, submission_id, revision, result.matched)
        review.stage_selfie(user.id, submission_id, selfie, result.matched, result.score)
    return FaceCheck(matched=result.matched, score=result.score, face_revision=revision)


@router.post("/liveliness", response_model=LivelinessResult)
def liveliness(user: VerificationUser, data: LivelinessInput, db: Database) -> LivelinessResult:
    with verification_errors():
        service.verification_store.save_liveliness(user.id, data.submission_id, data.face_revision, data.passed)
        if data.passed:
            review.submit_for_review(db, user.id, data.submission_id)
    return LivelinessResult(passed=data.passed)


@router.get("/status", response_model=VerificationStatus)
def verification_status(user: VerificationUser, response: Response) -> VerificationStatus:
    response.headers["Cache-Control"] = "no-store"
    return service.verification_store.status(
        user.id,
        email_verified=user.email_verified_at is not None,
        account_verified=user.verification_status == "verified",
    )
