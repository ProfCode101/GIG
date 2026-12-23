"""Members blocking and reporting each other.

Blocking works both ways and the database enforces it (migration 0016): a blocked pair can't apply to
each other's tasks or hire each other, through any endpoint. Reports go to the admin queue (admin.py).
"""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.safety.schemas import ReportCreate


def _member(db: Session, user_id: UUID):
    """Another member who can be blocked or reported: exists, not deleted, not GIG staff."""
    row = db.execute(
        text("""select u.id, u.full_name,
                       exists (select 1 from gig.staff_roles s where s.user_id = u.id) as staff
                from gig.users u where u.id = :id and u.deleted_at is null"""),
        {"id": user_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This member was not found")
    if row["staff"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "GIG staff accounts can't be blocked or reported")
    return row


def _not_me(me: UUID, other: UUID, action: str) -> None:
    if me == other:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can't {action} yourself")


def relationship(db: Session, me: UUID, other: UUID) -> dict:
    row = db.execute(
        text("""select
                  exists (select 1 from gig.user_blocks where blocker_user_id = :me and blocked_user_id = :other) as by_me,
                  exists (select 1 from gig.user_blocks where blocker_user_id = :other and blocked_user_id = :me) as me,
                  exists (select 1 from gig.user_reports where reporter_user_id = :me and reported_user_id = :other
                          and status = 'open') as report"""),
        {"me": me, "other": other},
    ).mappings().one()
    return {"blocked_by_me": row["by_me"], "blocked_me": row["me"], "open_report": row["report"]}


def block(db: Session, me: UUID, other: UUID) -> dict:
    _not_me(me, other, "block")
    _member(db, other)
    db.execute(
        text("""insert into gig.user_blocks (blocker_user_id, blocked_user_id) values (:me, :other)
                on conflict do nothing"""),
        {"me": me, "other": other},
    )
    db.commit()
    return relationship(db, me, other)


def unblock(db: Session, me: UUID, other: UUID) -> dict:
    db.execute(
        text("delete from gig.user_blocks where blocker_user_id = :me and blocked_user_id = :other"),
        {"me": me, "other": other},
    )
    db.commit()
    return relationship(db, me, other)


def blocked_users(db: Session, me: UUID) -> dict:
    rows = db.execute(
        text("""select u.id, u.full_name, b.created_at from gig.user_blocks b
                join gig.users u on u.id = b.blocked_user_id
                where b.blocker_user_id = :me order by b.created_at desc"""),
        {"me": me},
    ).mappings().all()
    return {"items": [{"user_id": r["id"], "full_name": r["full_name"], "blocked_at": r["created_at"]} for r in rows]}


def report(db: Session, me: UUID, data: ReportCreate) -> dict:
    _not_me(me, data.reported_user_id, "report")
    _member(db, data.reported_user_id)
    shared = {job["job_id"] for job in shared_jobs(db, me, data.reported_user_id, limit=None)}
    if data.job_id is not None and data.job_id not in shared:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That task isn't between you and this member")
    try:
        row = db.execute(
            text("""insert into gig.user_reports (reporter_user_id, reported_user_id, job_id, reason, details)
                    values (:me, :other, :job, :reason, :details) returning id, status, created_at"""),
            {"me": me, "other": data.reported_user_id, "job": data.job_id, "reason": data.reason,
             "details": data.details.strip()},
        ).mappings().one()
        # "Report received" in the reporter's notification bell (type and text already exist).
        db.execute(
            text("""select gig.notify(cast(:me as uuid), 'report_received', cast(:job as uuid), 'user_report',
                                      cast(:id as uuid), '{}'::jsonb, :dedupe)"""),
            {"me": me, "job": data.job_id, "id": row["id"], "dedupe": f"user_report:{row['id']}"},
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "You already reported this member. An admin is looking into it") from exc
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please describe what happened") from exc
    return dict(row)


def shared_jobs(db: Session, me: UUID, other: UUID, limit: int | None = 20) -> list[dict]:
    """Tasks that connect me and the other member (one posted it, the other applied or was hired)."""
    rows = db.execute(
        text("""select j.id, j.title from gig.jobs j
                where j.deleted_at is null
                  and ((j.client_user_id = :me and (j.hired_worker_user_id = :other or exists (
                          select 1 from gig.proposals p where p.job_id = j.id and p.worker_user_id = :other)))
                    or (j.client_user_id = :other and (j.hired_worker_user_id = :me or exists (
                          select 1 from gig.proposals p where p.job_id = j.id and p.worker_user_id = :me))))
                order by j.created_at desc limit :limit"""),
        {"me": me, "other": other, "limit": limit},
    ).mappings().all()
    return [{"job_id": r["id"], "title": r["title"]} for r in rows]
