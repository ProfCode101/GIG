from contextlib import contextmanager
from ipaddress import ip_address
from os import getenv
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.users.models import User
from app.modules.verification import service
from app.modules.verification.schema import (
    AnalyzedCard, FaceCheck, LivelinessInput, LivelinessResult, VerificationStatus,
)

router = APIRouter(prefix="/verification", tags=["Verification"])
store = service.VerificationStore()
Database = Annotated[Session, Depends(get_db)]


def verification_user(
    request: Request,
    db: Database,
    user_id: Annotated[UUID | None, Header(alias="X-Demo-User-ID")] = None,
) -> User:
    # Replace this dependency with the authenticated account once auth is ready.
    if getenv("VERIFICATION_DEMO_ENABLED") != "1":
        raise HTTPException(404, "Verification demo is disabled")
    try:
        local = request.client is not None and ip_address(request.client.host).is_loopback
    except ValueError:
        local = False
    if not local:
        # TODO: change later
        # raise HTTPException(403, "Verification demo is restricted to localhost")
        pass
    if user_id is None:
        raise HTTPException(400, "X-Demo-User-ID is required")
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise HTTPException(404, "User not found")
    if user.status not in {"active", "pending_verification"}:
        raise HTTPException(403, "Account cannot start verification")
    return user


VerificationUser = Annotated[User, Depends(verification_user)]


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
        scanned, portrait = service.analyze_card(read_image(image))
        submission_id = store.start(user.id, portrait)
    return AnalyzedCard(**scanned, submission_id=submission_id)


@router.post("/face_check", response_model=FaceCheck)
def face_check(
    user: VerificationUser,
    submission_id: Annotated[UUID, Form()],
    photo: Annotated[UploadFile, File()],
) -> FaceCheck:
    with verification_errors():
        selfie = read_image(photo)
        portrait, revision = store.begin_face(user.id, submission_id)
        result = service.compare_faces(portrait, selfie)
        store.save_face(user.id, submission_id, revision, result.matched)
    return FaceCheck(matched=result.matched, score=result.score, face_revision=revision)


@router.post("/liveliness", response_model=LivelinessResult)
def liveliness(user: VerificationUser, data: LivelinessInput) -> LivelinessResult:
    with verification_errors():
        store.save_liveliness(user.id, data.submission_id, data.face_revision, data.passed)
    return LivelinessResult(passed=data.passed)


@router.get("/status", response_model=VerificationStatus)
def verification_status(user: VerificationUser, response: Response) -> VerificationStatus:
    response.headers["Cache-Control"] = "no-store"
    return VerificationStatus(**store.status(
        user.id,
        phone_verified=user.mobile_verified_at is not None,
        account_verified=user.verification_status == "verified",
    ))
