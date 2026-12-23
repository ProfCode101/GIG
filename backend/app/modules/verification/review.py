"""Hand a finished NID + face check to the admins for review.

The NID upload and face check (api.py, service.py) keep their progress in memory only. This file
keeps a copy of the two photos while the user goes through those steps, and when the movement check
passes it saves them as a pending identity_verifications row: the row the admin queue reads.
Only an admin's decision (decide_verification() in gig_schema.sql) marks the user as verified.
"""

import hashlib
import hmac
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from os import getenv
from threading import Lock
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.verification.models import ConfirmedNid, IdentityFile, IdentityVerification
from app.modules.verification.service import ProcessorUnavailable, SubmissionConflict

MAX_SIDE = 1600  # long edge of a saved photo, in pixels: plenty to read an NID card
MAX_SAVED_BYTES = 5 * 1024 * 1024  # identity_files.size_bytes limit in gig_schema.sql


@dataclass
class _Staged:
    submission_id: UUID
    front: bytes | None = None
    selfie: bytes | None = None
    face_matched: bool | None = None
    face_score: float | None = None


_staged: dict[UUID, _Staged] = {}
_lock = Lock()


def identity_cipher() -> Fernet:
    try:
        return Fernet((getenv("NID_DATA_ENCRYPTION_KEY") or "").encode())
    except ValueError as exc:
        raise ProcessorUnavailable("NID details storage is not configured.") from exc


# ---------- called by the existing verification endpoints ----------


def stage_document(user_id: UUID, submission_id: UUID, image: bytes) -> None:
    """Keep the NID photo from /verification/analyze. A new upload starts a new submission."""
    with _lock:
        _staged[user_id] = _Staged(submission_id, front=image)


def stage_selfie(user_id: UUID, submission_id: UUID, image: bytes, matched: bool, score: float) -> None:
    """Keep the latest selfie from /verification/face_check and its face match result."""
    with _lock:
        staged = _staged.get(user_id)
        if staged is None or staged.submission_id != submission_id:
            return
        staged.selfie, staged.face_matched, staged.face_score = image, matched, score


def submit_for_review(db: Session, user_id: UUID, submission_id: UUID) -> None:
    """Save the finished submission as a pending request for the admins."""
    with _lock:
        staged = _staged.get(user_id)
    if staged is None or staged.submission_id != submission_id or not staged.front or not staged.selfie:
        raise SubmissionConflict("Your ID photo was lost. Please upload your national ID again.")

    user = db.get(User, user_id)
    if user is None or user.verification_status == "verified":
        return

    cipher = identity_cipher()
    nid_number = _confirmed_nid_number(db, cipher, user_id, submission_id)
    number_hmac = hmac.new(_hmac_key(), nid_number.encode(), hashlib.sha256).digest()

    front = _save_image(db, cipher, user_id, "document_front", staged.front)
    selfie = _save_image(db, cipher, user_id, "selfie", staged.selfie)
    duplicate_of = db.scalar(
        select(IdentityVerification.user_id).where(
            IdentityVerification.document_number_hmac == number_hmac,
            IdentityVerification.status == "verified",
            IdentityVerification.user_id != user_id,
        ).limit(1)
    )
    face = {
        "face_match_status": "done",
        "face_match_score": min(max(staged.face_score or 0.0, 0.0), 1.0),
        "face_match_result": "match" if staged.face_matched else "no_match",
        "face_match_provider": "opencv-sface",
        "document_face_found": True,
        "selfie_face_found": True,
    }

    # Only one pending request per user (identity_one_pending): a resubmission replaces its files.
    pending = db.scalar(
        select(IdentityVerification).where(
            IdentityVerification.user_id == user_id, IdentityVerification.status == "pending"
        )
    )
    if pending is None:
        pending = IdentityVerification(user_id=user_id, document_type="nid")
        db.add(pending)
    else:
        pending.version += 1
        pending.created_at = datetime.now(timezone.utc)
    pending.document_number_encrypted = cipher.encrypt(nid_number.encode())
    pending.document_number_hmac = number_hmac
    pending.front_file_id = front.id
    pending.selfie_file_id = selfie.id
    pending.liveness_result = "passed"
    pending.flag_duplicate_of_user_id = duplicate_of
    for field, value in face.items():
        setattr(pending, field, value)

    user.verification_status = "pending"
    db.commit()
    with _lock:
        if _staged.get(user_id) is staged:
            del _staged[user_id]


# ---------- helpers ----------


def _hmac_key() -> bytes:
    key = getenv("NID_DATA_ENCRYPTION_KEY") or ""
    return hashlib.sha256(b"trustgig-nid-number:" + key.encode()).digest()


def _confirmed_nid_number(db: Session, cipher: Fernet, user_id: UUID, submission_id: UUID) -> str:
    confirmed = db.get(ConfirmedNid, user_id)
    if confirmed is None or confirmed.submission_id != submission_id:
        raise SubmissionConflict("Confirm your NID details before the face check.")
    try:
        return json.loads(cipher.decrypt(confirmed.details_encrypted))["nid_number"]
    except (InvalidToken, KeyError, ValueError) as exc:
        raise ProcessorUnavailable("Your NID details could not be read. Please upload your ID again.") from exc


def _save_image(db: Session, cipher: Fernet, user_id: UUID, kind: str, payload: bytes) -> IdentityFile:
    """Re-encode as JPEG (drops EXIF such as GPS location), encrypt, and store it."""
    try:
        with Image.open(io.BytesIO(payload)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise SubmissionConflict("The photo could not be read. Please upload it again.") from exc
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=85)
    jpeg = output.getvalue()
    if len(jpeg) > MAX_SAVED_BYTES:
        raise SubmissionConflict("The photo is too large. Please use a smaller image.")

    record = IdentityFile(
        user_id=user_id,
        kind=kind,
        storage_key_encrypted=cipher.encrypt(jpeg),
        content_sha256=hashlib.sha256(jpeg).digest(),
        mime_type="image/jpeg",
        size_bytes=len(jpeg),
        exif_stripped=True,
    )
    db.add(record)
    db.flush()
    return record
