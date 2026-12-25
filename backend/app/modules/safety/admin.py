"""Admin side of user safety: the reports queue, and suspending or reactivating accounts.

A suspended account has users.status = 'suspended'. The existing login and token checks already refuse
any account that isn't 'active', so suspending logs the person out at once; their sessions are revoked
too. Every decision is written to the audit log.
"""

import json
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.safety.schemas import ReportDecision, SuspendRequest

REPORT_STATUSES = ("open", "resolved", "dismissed")
USER_STATUSES = ("active", "suspended")


def _act_as_admin(db: Session, admin_id: UUID) -> None:
    db.execute(text("select set_config('app.user_id', :uid, true), set_config('app.actor_role', 'admin', true)"),
               {"uid": str(admin_id)})


def _audit(db: Session, admin_id: UUID, action: str, target_type: str, target: UUID, meta: dict) -> None:
    _act_as_admin(db, admin_id)
    db.execute(text("select gig.audit(:action, :type, cast(:target as uuid), cast(:meta as jsonb))"),
               {"action": action, "type": target_type, "target": str(target), "meta": json.dumps(meta, default=str)})



# ---------- reports ----------

_REPORT_COLUMNS = """
    r.id, r.reason, r.details, r.status, r.created_at, r.job_id, j.title as job_title,
    r.handled_at, h.full_name as handled_by_name, r.handling_note,
    a.id as a_id, a.full_name as a_name, a.email as a_email, a.status as a_status,
    b.id as b_id, b.full_name as b_name, b.email as b_email, b.status as b_status,
    (select count(*) from gig.user_reports x where x.reported_user_id = r.reported_user_id) as against,
    r.source, r.message_id, m.body as message_body, m.created_at as message_sent_at,
    (mh.message_id is not null) as message_hidden
"""
_REPORT_FROM = """
    from gig.user_reports r
    join gig.users a on a.id = r.reporter_user_id
    join gig.users b on b.id = r.reported_user_id
    left join gig.jobs j on j.id = r.job_id
    left join gig.users h on h.id = r.handled_by
    left join gig.messages m on m.id = r.message_id
    left join gig.message_hides mh on mh.message_id = r.message_id
"""


def _report_out(r) -> dict:
    return {
        "id": r["id"], "reason": r["reason"], "details": r["details"], "status": r["status"],
        "created_at": r["created_at"], "job_id": r["job_id"], "job_title": r["job_title"],
        "handled_at": r["handled_at"], "handled_by_name": r["handled_by_name"], "handling_note": r["handling_note"],
        "reporter": {"user_id": r["a_id"], "full_name": r["a_name"], "email": r["a_email"], "account_status": r["a_status"]},
        "reported": {"user_id": r["b_id"], "full_name": r["b_name"], "email": r["b_email"], "account_status": r["b_status"]},
        "reports_against_reported": r["against"],
        "source": r["source"],
        "message": None if r["message_id"] is None else {
            "id": r["message_id"], "body": r["message_body"], "sent_at": r["message_sent_at"],
            "hidden": r["message_hidden"],
        },
    }


def list_reports(db: Session, *, report_status: str, limit: int, offset: int) -> dict:
    order = "r.created_at asc" if report_status == "open" else "r.handled_at desc"  # oldest open report first
    rows = db.execute(
        text(f"select {_REPORT_COLUMNS} {_REPORT_FROM} where r.status = :status order by {order} limit :limit offset :offset"),
        {"status": report_status, "limit": limit, "offset": offset},
    ).mappings().all()
    counts = {key: 0 for key in REPORT_STATUSES}
    for key, count in db.execute(text("select status, count(*) from gig.user_reports group by status")):
        counts[key] = count
    return {"items": [_report_out(r) for r in rows], "total": counts[report_status], "counts": counts}


def _report(db: Session, report_id: UUID):
    row = db.execute(text(f"select {_REPORT_COLUMNS} {_REPORT_FROM} where r.id = :id"), {"id": report_id}).mappings().first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found")
    return row


def decide_report(db: Session, admin_id: UUID, report_id: UUID, data: ReportDecision) -> dict:
    row = _report(db, report_id)
    if row["status"] != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This report was already handled")
    if admin_id in (row["a_id"], row["b_id"]):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't handle a report you are part of")
    _close_report(db, admin_id, report_id, data.decision, data.note.strip())
    db.commit()
    return _report_out(_report(db, report_id))


def _close_report(db: Session, admin_id: UUID, report_id: UUID, decision: str, note: str) -> None:
    db.execute(
        text("""update gig.user_reports set status = :decision, handled_by = :admin, handled_at = now(),
                       handling_note = :note where id = :id and status = 'open'"""),
        {"decision": decision, "admin": admin_id, "note": note, "id": report_id},
    )
    _audit(db, admin_id, f"user_report.{decision}", "user_report", report_id, {"note": note})


# ---------- users ----------

# Members only: staff accounts are managed elsewhere and can't be suspended here.
_USERS = """
    from gig.users u
    left join gig.account_suspensions s on s.user_id = u.id and s.lifted_at is null
    where u.deleted_at is null and u.status in ('active', 'suspended')
"""
_USER_COLUMNS = """
    u.id, u.full_name, u.email, u.mobile_e164, u.status, u.verification_status, u.created_at,
    array_remove(array[
        case when exists (select 1 from gig.client_profiles c where c.user_id = u.id) then 'client' end,
        case when exists (select 1 from gig.gig_worker_profiles w where w.user_id = u.id) then 'worker' end
    ], null) as roles,
    (select count(*) from gig.user_reports r where r.reported_user_id = u.id and r.status = 'open') as open_reports,
    exists (select 1 from gig.staff_roles st where st.user_id = u.id) as staff,
    s.reason as suspension_reason, s.suspended_at
"""


def _user_out(r) -> dict:
    return {
        "user_id": r["id"], "full_name": r["full_name"], "email": r["email"], "phone": r["mobile_e164"],
        "account_status": r["status"], "verification_status": r["verification_status"], "roles": list(r["roles"] or []),
        "registered_at": r["created_at"], "open_reports": r["open_reports"], "is_admin": r["staff"],
        "suspension_reason": r["suspension_reason"], "suspended_at": r["suspended_at"],
    }


def list_users(db: Session, *, user_status: str | None, q: str | None, limit: int, offset: int) -> dict:
    where, params = "", {"limit": limit, "offset": offset}
    if q and q.strip():
        where += " and (u.full_name ilike :q or u.email ilike :q or u.mobile_e164 ilike :q)"
        params["q"] = f"%{q.strip()}%"
    counts = {key: 0 for key in USER_STATUSES}
    for key, count in db.execute(text(f"select u.status, count(*) {_USERS} {where} group by u.status"), params):
        counts[key] = count
    if user_status is not None:
        where += " and u.status = :status"
        params["status"] = user_status
    rows = db.execute(
        text(f"""select {_USER_COLUMNS} {_USERS} {where}
                 order by (u.status = 'suspended') desc, open_reports desc, u.created_at desc
                 limit :limit offset :offset"""),
        params,
    ).mappings().all()
    total = counts[user_status] if user_status else sum(counts.values())
    return {"items": [_user_out(r) for r in rows], "total": total, "counts": counts}


def _user(db: Session, user_id: UUID):
    row = db.execute(text(f"select {_USER_COLUMNS} {_USERS} and u.id = :id"), {"id": user_id}).mappings().first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    return row


def suspend(db: Session, admin_id: UUID, user_id: UUID, data: SuspendRequest) -> dict:
    if user_id == admin_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't suspend your own account")
    row = _user(db, user_id)
    if row["staff"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Admin and staff accounts can't be suspended here")
    if row["status"] == "suspended":
        raise HTTPException(status.HTTP_409_CONFLICT, "This account is already suspended")
    if row["status"] != "active":  # reactivating sets 'active', so this must be where it started
        raise HTTPException(status.HTTP_409_CONFLICT, "Only active accounts can be suspended")
    if data.report_id is not None:
        report = _report(db, data.report_id)
        if report["b_id"] != user_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "That report is about a different member")

    reason = data.reason.strip()
    db.execute(
        text("""insert into gig.account_suspensions (user_id, reason, report_id, suspended_by)
                values (:user, :reason, :report, :admin)"""),
        {"user": user_id, "reason": reason, "report": data.report_id, "admin": admin_id},
    )
    db.execute(text("update gig.users set status = 'suspended', updated_at = now() where id = :id"), {"id": user_id})
    db.execute(
        text("""update gig.user_sessions set revoked_at = now(), revoked_reason = 'account_suspended'
                where user_id = :id and revoked_at is null"""),
        {"id": user_id},
    )
    _audit(db, admin_id, "account.suspended", "user", user_id, {"reason": reason, "report_id": data.report_id})
    if data.report_id is not None:
        _close_report(db, admin_id, data.report_id, "resolved", f"Account suspended: {reason}")
    db.commit()
    return _user_out(_user(db, user_id))


def reactivate(db: Session, admin_id: UUID, user_id: UUID) -> dict:
    row = _user(db, user_id)
    if row["status"] != "suspended":
        raise HTTPException(status.HTTP_409_CONFLICT, "This account isn't suspended")
    db.execute(
        text("""update gig.account_suspensions set lifted_by = :admin, lifted_at = now()
                where user_id = :id and lifted_at is null"""),
        {"admin": admin_id, "id": user_id},
    )
    db.execute(text("update gig.users set status = 'active', updated_at = now() where id = :id"), {"id": user_id})
    _audit(db, admin_id, "account.reactivated", "user", user_id, {})
    db.commit()
    return _user_out(_user(db, user_id))


def suspension_reason(db: Session, user_id: UUID) -> str | None:
    """Why this account is suspended, for the login message."""
    return db.scalar(
        text("select reason from gig.account_suspensions where user_id = :id and lifted_at is null"), {"id": user_id}
    )
