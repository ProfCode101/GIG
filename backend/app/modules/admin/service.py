"""Admin verification review: the queue, one request with its photos, approve and reject.

The database does the decision itself: decide_verification() in gig_schema.sql checks the admin's
permission, refuses a request that was already decided or changed (version), refuses an admin
reviewing their own request, sets users.verification_status, writes the audit log and notifies the user.
"""

import base64
import json
import re
from uuid import UUID

from cryptography.fernet import InvalidToken
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.modules.admin.dependencies import is_admin
from app.modules.admin.schemas import RejectRequest
from app.modules.users.models import User
from app.modules.verification.models import ConfirmedNid
from app.modules.verification.review import identity_cipher

DB_RULES = {
    "GIG_STAFF_REQUIRED": (403, "Admin access required"),
    "GIG_ADMIN_REQUIRED": (403, "Admin access required"),
    "GIG_ALREADY_DECIDED": (409, "This request was already decided or has changed. Reload and try again"),
    "GIG_STAFF_CONFLICT_OF_INTEREST": (403, "You can't review your own verification"),
}

QUEUE_STATUSES = ("pending", "not_submitted", "rejected", "verified")

# Users who can appear in the queue: confirmed email, not deleted, not staff.
_PEOPLE = """
    FROM gig.users u
    LEFT JOIN LATERAL (
        SELECT * FROM gig.identity_verifications v
        WHERE v.user_id = u.id ORDER BY v.created_at DESC LIMIT 1
    ) v ON true
    WHERE u.deleted_at IS NULL
      AND u.email_verified_at IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM gig.staff_roles s WHERE s.user_id = u.id)
"""

_COLUMNS = """
    u.id AS user_id, u.full_name, u.email, u.mobile_e164 AS phone, u.created_at AS registered_at,
    u.verification_status, u.status AS account_status, u.email_verified_at,
    ARRAY_REMOVE(ARRAY[
        CASE WHEN EXISTS (SELECT 1 FROM gig.client_profiles c WHERE c.user_id = u.id) THEN 'client' END,
        CASE WHEN EXISTS (SELECT 1 FROM gig.gig_worker_profiles w WHERE w.user_id = u.id) THEN 'worker' END
    ], NULL) AS roles,
    v.id AS request_id, v.created_at AS submitted_at, v.reviewed_at, v.face_match_score::float AS face_match_score,
    v.face_match_result, (v.flag_duplicate_of_user_id IS NOT NULL) AS flag_duplicate,
    v.flag_duplicate_of_user_id, v.rejection_reason_code, v.rejection_note, v.version,
    v.front_file_id, v.selfie_file_id
"""

_ORDER = {
    "pending": "(v.flag_duplicate_of_user_id IS NOT NULL) DESC, v.created_at ASC",  # flagged first, then oldest
    "not_submitted": "u.created_at DESC",
    "rejected": "v.reviewed_at DESC NULLS LAST",
    "verified": "u.verified_at DESC NULLS LAST",
}


def _act_as(db: Session, user_id: UUID) -> None:
    """Tell the database who is calling; its functions check this user's permissions."""
    db.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(user_id)})


def _raise_for_db_error(exc: DBAPIError) -> None:
    match = re.search(r"GIG_[A-Z_]+", str(getattr(exc, "orig", "")))
    if match and match.group(0) in DB_RULES:
        code, message = DB_RULES[match.group(0)]
        raise HTTPException(code, message) from exc
    if getattr(getattr(exc, "orig", None), "sqlstate", None) == "23514":  # a CHECK rule, e.g. self-review
        raise HTTPException(status.HTTP_409_CONFLICT, "This decision is not allowed for this request") from exc
    raise exc


def _item(row) -> dict:
    return {
        "user_id": row.user_id,
        "full_name": row.full_name,
        "email": row.email,
        "phone": row.phone,
        "roles": list(row.roles or []),
        "registered_at": row.registered_at,
        "verification_status": row.verification_status,
        "request_id": row.request_id,
        "submitted_at": row.submitted_at,
        "reviewed_at": row.reviewed_at,
        "face_match_score": row.face_match_score,
        "face_match_result": row.face_match_result,
        "flag_duplicate": bool(row.flag_duplicate),
        "rejection_reason_code": row.rejection_reason_code,
    }


# ---------- for every signed-in user ----------


def my_access(db: Session, user: User) -> dict:
    row = db.execute(
        text("""
            SELECT id, status, created_at, reviewed_at, rejection_reason_code, rejection_note
            FROM gig.identity_verifications WHERE user_id = :uid ORDER BY created_at DESC LIMIT 1
        """),
        {"uid": user.id},
    ).first()
    latest = None
    if row is not None:
        latest = {
            "id": row.id,
            "status": row.status,
            "submitted_at": row.created_at,
            "reviewed_at": row.reviewed_at,
            "rejection_reason_code": row.rejection_reason_code,
            "rejection_note": row.rejection_note,
        }
    return {
        "is_admin": is_admin(db, user),
        "verification_status": user.verification_status,
        "latest_request": latest,
    }


# ---------- admin only ----------


def list_queue(db: Session, *, queue_status: str, q: str | None, limit: int, offset: int) -> dict:
    params: dict = {"status": queue_status, "limit": limit, "offset": offset}
    search = ""
    if q:
        search = " AND (u.full_name ILIKE :q OR u.email ILIKE :q OR u.mobile_e164 ILIKE :q)"
        params["q"] = f"%{q.strip()}%"

    rows = db.execute(
        text(f"SELECT {_COLUMNS} {_PEOPLE} AND u.verification_status = :status {search} "
             f"ORDER BY {_ORDER[queue_status]} LIMIT :limit OFFSET :offset"),
        params,
    ).all()
    total = db.scalar(text(f"SELECT count(*) {_PEOPLE} AND u.verification_status = :status {search}"), params)
    counts = {key: 0 for key in QUEUE_STATUSES}
    for key, count in db.execute(text(f"SELECT u.verification_status, count(*) {_PEOPLE} GROUP BY 1")).all():
        counts[key] = count
    return {"items": [_item(row) for row in rows], "total": total, "limit": limit, "offset": offset, "counts": counts}


def _find(db: Session, user_id: UUID):
    row = db.execute(text(f"SELECT {_COLUMNS} {_PEOPLE} AND u.id = :uid"), {"uid": user_id}).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This user was not found in the verification queue")
    return row


def _image(db: Session, file_id: UUID | None) -> str | None:
    """Decrypt one identity photo. authorize_identity_file_view() checks permission and logs the view."""
    if file_id is None:
        return None
    try:
        encrypted = db.scalar(text("SELECT gig.authorize_identity_file_view(CAST(:fid AS uuid))"), {"fid": file_id})
    except DBAPIError as exc:
        if "GIG_FILE_PURGED" in str(getattr(exc, "orig", "")):
            return None
        _raise_for_db_error(exc)
    if encrypted is None:
        return None
    try:
        jpeg = identity_cipher().decrypt(bytes(encrypted))
    except InvalidToken:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def _nid(db: Session, user_id: UUID) -> dict | None:
    confirmed = db.get(ConfirmedNid, user_id)
    if confirmed is None:
        return None
    try:
        details = json.loads(identity_cipher().decrypt(confirmed.details_encrypted))
    except (InvalidToken, ValueError):
        return None
    return {key: details.get(key) for key in ("nid_number", "full_name", "date_of_birth", "father_name", "mother_name")}


def request_detail(db: Session, admin_id: UUID, user_id: UUID) -> dict:
    row = _find(db, user_id)
    _act_as(db, admin_id)
    detail = {
        **_item(row),
        "account_status": row.account_status,
        "email_verified_at": row.email_verified_at,
        "rejection_note": row.rejection_note,
        "earlier_submissions": db.scalar(
            text("SELECT count(*) FROM gig.identity_verifications WHERE user_id = :uid AND id <> :rid"),
            {"uid": user_id, "rid": row.request_id},
        ) if row.request_id else 0,
        "duplicate_of_name": db.scalar(text("SELECT full_name FROM gig.users WHERE id = :id"),
                                       {"id": row.flag_duplicate_of_user_id}) if row.flag_duplicate_of_user_id else None,
        "nid": _nid(db, user_id) if row.request_id else None,
        "document_image": _image(db, row.front_file_id),
        "selfie_image": _image(db, row.selfie_file_id),
        "can_decide": row.verification_status == "pending" and row.request_id is not None,
    }
    db.commit()  # keeps the audit rows for the photos that were viewed
    return detail


def _decide(db: Session, admin_id: UUID, user_id: UUID, decision: str, reason: str | None, note: str | None) -> dict:
    row = _find(db, user_id)
    if row.request_id is None or row.verification_status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "This user has no documents waiting for review")
    _act_as(db, admin_id)
    try:
        db.execute(
            text("SELECT gig.decide_verification(CAST(:id AS uuid), CAST(:decision AS text), CAST(:reason AS text), "
                 "CAST(:note AS text), CAST(:version AS int))"),
            {"id": row.request_id, "decision": decision, "reason": reason, "note": note, "version": row.version},
        )
        db.commit()
    except DBAPIError as exc:
        db.rollback()
        _raise_for_db_error(exc)
    return _item(_find(db, user_id))


def approve(db: Session, admin_id: UUID, user_id: UUID) -> dict:
    return _decide(db, admin_id, user_id, "verified", None, None)


def reject(db: Session, admin_id: UUID, user_id: UUID, data: RejectRequest) -> dict:
    return _decide(db, admin_id, user_id, "rejected", data.reason_code, data.note)
