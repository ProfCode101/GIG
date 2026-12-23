"""A client looks at the applicants of their own job and hires one.

The hiring itself (escrow money, accepting one application, closing the others) is the payments
module's escrow.hire(), reused as it is. This file adds what the client needs to choose well
(ratings, reviews count, completed tasks, skills) and tells every applicant the outcome through
the database's notify(), which the notifications module already reads.
"""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.payments import escrow

JOB_SQL = """
    select j.id, j.title, j.status, c.name_en as category, j.budget_poisha, j.duration_value, j.duration_unit,
           j.is_remote, a.name_en as area, j.created_at as posted_at, j.hire_by_at, j.moderation_status,
           j.client_user_id,
           (select count(*) from gig.proposals p where p.job_id = j.id and p.status = 'pending'
              and not gig.users_blocked(p.worker_user_id, p.client_user_id)) as pending,
           (select count(*) from gig.proposals p where p.job_id = j.id and p.status <> 'withdrawn'
              and not gig.users_blocked(p.worker_user_id, p.client_user_id)) as total,
           hw.id as hired_id, hw.full_name as hired_name
    from gig.jobs j
    left join gig.categories c on c.id = j.category_id
    left join gig.areas a on a.id = j.area_id
    left join gig.users hw on hw.id = j.hired_worker_user_id
    where j.deleted_at is null
"""


def _job_out(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "status": row["status"],
        "category": row["category"],
        "budget_taka": row["budget_poisha"] // 100,
        "duration_value": row["duration_value"],
        "duration_unit": row["duration_unit"],
        "is_remote": row["is_remote"],
        "area": row["area"],
        "posted_at": row["posted_at"],
        "hire_by_at": row["hire_by_at"],
        "pending_applicants": row["pending"],
        "total_applicants": row["total"],
        "hired_worker": {"user_id": row["hired_id"], "full_name": row["hired_name"]} if row["hired_id"] else None,
        "moderation_status": row["moderation_status"],
    }


def list_my_jobs(db: Session, user_id: UUID, *, limit: int, offset: int) -> dict:
    total = db.execute(
        text("select count(*) from gig.jobs where client_user_id = :uid and deleted_at is null"), {"uid": user_id}
    ).scalar_one()
    rows = db.execute(
        text(JOB_SQL + " and j.client_user_id = :uid order by j.created_at desc limit :limit offset :offset"),
        {"uid": user_id, "limit": limit, "offset": offset},
    ).mappings().all()
    return {"items": [_job_out(r) for r in rows], "total": total}


def _my_job(db: Session, user_id: UUID, job_id: UUID):
    row = db.execute(text(JOB_SQL + " and j.id = :job"), {"job": job_id}).mappings().first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    if row["client_user_id"] != user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the client who posted this job can see its applicants")
    return row


def _closed_reason(job) -> str | None:
    """Why the client can't hire on this job right now (None = they can)."""
    if job["moderation_status"] == "bad":
        return "This job was rejected by moderation, so nobody can be hired for it"
    if job["status"] == "posted":
        return "Fund this job first. Workers can apply once the money is held in escrow"
    if job["status"] == "cancelled":
        return "This job was cancelled"
    if job["status"] != "funded":
        return "You already hired someone for this job"
    if job["hire_by_at"] <= datetime.now(timezone.utc):
        return "The time to choose a worker for this job has passed"
    return None


def _applicants(db: Session, job_id: UUID, job_open: bool) -> list[dict]:
    rows = db.execute(
        text(
            """select p.id, p.status, p.rejection_reason, p.cover_letter, p.bid_poisha, p.delivery_value,
                      p.delivery_unit, p.created_at, u.id as worker_id, u.full_name,
                      (u.verification_status = 'verified') as verified,
                      (u.verification_status = 'verified' and u.status = 'active' and u.deleted_at is null) as hireable,
                      r.average, coalesce(r.n, 0) as rating_count,
                      (select count(*) from gig.jobs dj where dj.hired_worker_user_id = u.id
                         and dj.status = 'payment_released' and dj.deleted_at is null) as completed,
                      coalesce((select array_agg(s.name_en order by s.name_en) from gig.worker_skills ws
                                join gig.skills s on s.id = ws.skill_id where ws.worker_user_id = u.id), '{}') as skills
               from gig.proposals p
               join gig.users u on u.id = p.worker_user_id
               left join lateral (
                   select round(avg(rv.rating)::numeric, 1) as average, count(*) as n from gig.reviews rv
                   where rv.worker_user_id = u.id and rv.reviewee_role = 'worker'
                     and rv.visible_at is not null and rv.hidden_at is null
               ) r on true
               where p.job_id = :job and p.status <> 'withdrawn'
                 and not gig.users_blocked(p.worker_user_id, p.client_user_id)  -- Feature 3: blocked people are hidden
               order by (p.status = 'accepted') desc, (p.status = 'pending') desc, p.created_at"""
        ),
        {"job": job_id},
    ).mappings().all()
    return [
        {
            "proposal_id": r["id"],
            "status": r["status"],
            "rejection_reason": r["rejection_reason"],
            "worker_id": r["worker_id"],
            "full_name": r["full_name"],
            "verified": r["verified"],
            "rating_average": float(r["average"]) if r["average"] is not None else None,
            "rating_count": r["rating_count"],
            "completed_tasks": r["completed"],
            "skills": list(r["skills"]),
            "message": r["cover_letter"],
            "price_taka": r["bid_poisha"] // 100,
            "delivery_value": r["delivery_value"],
            "delivery_unit": r["delivery_unit"],
            "applied_at": r["created_at"],
            "can_hire": job_open and r["status"] == "pending" and r["hireable"],
        }
        for r in rows
    ]


def job_applicants(db: Session, user_id: UUID, job_id: UUID) -> dict:
    job = _my_job(db, user_id, job_id)
    reason = _closed_reason(job)
    return {
        "job": _job_out(job),
        "can_hire": reason is None,
        "hiring_closed_reason": reason,
        "applicants": _applicants(db, job_id, reason is None),
    }


def hire(db: Session, user_id: UUID, job_id: UUID, proposal_id: UUID) -> dict:
    job = _my_job(db, user_id, job_id)
    chosen = db.execute(
        text("select worker_user_id, status from gig.proposals where id = :id and job_id = :job"),
        {"id": proposal_id, "job": job_id},
    ).mappings().first()
    if chosen is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    if db.scalar(text("select gig.users_blocked(:a, :b)"), {"a": chosen["worker_user_id"], "b": user_id}):
        raise HTTPException(status.HTTP_409_CONFLICT, "You and this worker have blocked each other")

    notified = 0
    if chosen["status"] == "accepted":  # pressed twice: already hired, nothing more to do
        return {**job_applicants(db, user_id, job_id), "notified": notified}
    reason = _closed_reason(job)
    if reason:
        raise HTTPException(status.HTTP_409_CONFLICT, reason)

    others = db.execute(
        text("select id, worker_user_id from gig.proposals where job_id = :job and status = 'pending' and id <> :id"),
        {"job": job_id, "id": proposal_id},
    ).mappings().all()

    escrow.hire(db, user_id, job_id, proposal_id)  # the teammates' escrow code: moves the money and closes the rest

    # Tell everyone. 'hired' -> "You were accepted"; 'proposal_rejected' -> "was not selected".
    def notify(worker_id, kind, entity_type, entity_id, dedupe):
        db.execute(
            text("""select gig.notify(cast(:user as uuid), :kind, cast(:job as uuid), :etype, cast(:entity as uuid),
                                      '{}'::jsonb, :dedupe)"""),
            {"user": str(worker_id), "kind": kind, "job": str(job_id), "etype": entity_type,
             "entity": str(entity_id), "dedupe": dedupe},
        )

    notify(chosen["worker_user_id"], "hired", "job", job_id, f"hired:{proposal_id}")
    notified += 1
    for other in others:
        notify(other["worker_user_id"], "proposal_rejected", "proposal", other["id"], f"not_selected:{other['id']}")
        notified += 1
    db.commit()
    return {**job_applicants(db, user_id, job_id), "notified": notified}
