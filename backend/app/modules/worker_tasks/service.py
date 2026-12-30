"""Worker features: browse tasks, view a task, apply, withdraw, and list my applications.

The database already enforces the rules (see gig_schema.sql): the view v_job_browse only shows
open tasks, apply_to_job() checks the deadline and the limits, withdraw_proposal() only lets a
worker withdraw an application that has not been answered yet. This file asks the database
and turns its answers into clear messages.
"""

import re
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.modules.worker_tasks.schemas import ApplyRequest
from app.modules.users.models import User
from app.modules.verification.access import is_demo_verified

# The sort options of the Find Work page: the value sent by the frontend -> the SQL "order by".
# A dictionary, because a sort order cannot be passed as a bound parameter; the user only picks a
# key, never writes SQL. To add a sort: a line here, in TaskSort (frontend types.ts) and in the
# Literal of browse_tasks (api.py).
SORTS = {
    "newest": "created_at desc",
    "oldest": "created_at asc",
    "budget_high": "budget_poisha desc, created_at desc",
    "budget_low": "budget_poisha asc, created_at desc",
    "deadline": "deadline_at asc",
}


# Database error codes -> (HTTP status, message), used by _raise_for_db_error below.
DB_RULES = {
    "GIG_NOT_AUTHENTICATED": (401, "Please log in first"),
    "GIG_ACCOUNT_NOT_ACTIVE": (403, "Your account is not active"),
    "GIG_VERIFICATION_REQUIRED": (403, "Your identity must be verified first"),
    "GIG_NOT_A_WORKER": (403, "Only workers can do this"),
    "GIG_UNKNOWN_JOB": (404, "This task was not found"),
    "GIG_JOB_NOT_OPEN": (409, "This task is not open for applications"),
    "GIG_APPLICATIONS_CLOSED": (409, "The deadline to apply for this task has passed"),
    "GIG_TOO_MANY_PENDING_PROPOSALS": (409, "You have too many pending applications. Withdraw one first"),
    "GIG_CONTACT_DETAILS_NOT_ALLOWED": (422, "Please do not put phone numbers or email addresses in your message"),
    "GIG_NOT_YOUR_PROPOSAL": (404, "Application not found"),
    "GIG_ONLY_PENDING_CAN_BE_WITHDRAWN": (409, "Only an application that has not been answered yet can be withdrawn"),
}


# ---------- small helpers ----------


def _act_as(db: Session, user_id: UUID) -> None:
    """Tell the database who is calling. Its functions and security rules read this."""
    user = db.get(User, user_id)
    demo_id = str(user_id) if user is not None and is_demo_verified(user) else ''
    # Transaction-local and set only after checking server-owned demo state.
    db.execute(text("SELECT set_config('app.user_id', :uid, true), "
                    "set_config('app.demo_verified_user_id', :demo_id, true)"),
               {"uid": str(user_id), "demo_id": demo_id})


def _raise_for_db_error(exc: DBAPIError) -> None:
    """Turn a database rule error into a clear HTTP error. Unknown errors are re-raised."""
    original = getattr(exc, "orig", None)
    match = re.search(r"GIG_[A-Z_]+", str(original))
    if match and match.group(0) in DB_RULES:
        code, message = DB_RULES[match.group(0)]
        raise HTTPException(code, message) from exc

    sqlstate = getattr(original, "sqlstate", None)
    if sqlstate == "23505":  
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already applied to this task") from exc
    if sqlstate == "23514": 
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This application is not allowed for this task") from exc
    raise exc


def _short(description: str, limit: int = 200) -> str:
    """Cut a long description to about 200 characters for the job cards."""
    description = description.strip()
    return description if len(description) <= limit else description[:limit].rstrip() + "..."


def _task_summary(row) -> dict:
    """Turn one v_job_browse row into a TaskSummary (schemas.py), the shape of one job card."""
    return {
        "id": row["id"],
        "title": row["title"],
        "summary": _short(row["description"]),
        "budget_taka": row["budget_poisha"] // 100,  # money is stored in poisha, 100 poisha = 1 taka
        "duration_value": row["duration_value"],
        "duration_unit": row["duration_unit"],
        "deadline_at": row["deadline_at"],
        "is_remote": row["is_remote"],
        "category_id": row["category_id"],
        "category_name": row["category_en"],
        "district_name": row["district_en"],
        "area_name": row["area_en"],
        "applications": row["proposals_bucket"],  # a range like "5_to_10", not the exact number
        "posted_at": row["created_at"],
    }





def browse_tasks(
    db: Session,
    user_id: UUID,
    *,
    q: str | None,
    category_id: int | None,
    division_id: int | None,
    district_id: int | None,
    area_id: int | None,
    remote: bool | None,
    min_budget_taka: int | None,
    max_budget_taka: int | None,
    sort: str,
    limit: int,
    offset: int,
) -> dict:
    """Search, filter, sort and page through the tasks a worker can apply to.

    A filter that is None is ignored. Filters that are given must all match.
    Returns one page of tasks in "items" and the number of all matches in "total".
    """
    # Tell the database who is asking; its security rules read this.
    _act_as(db, user_id)

    # Step 1: build the WHERE clause one condition at a time.
    # "where" holds fixed SQL text; user input goes only into "params" as bound values (:name),
    # so it is never run as SQL (no SQL injection).
    where = ["true"]  # keeps the clause valid when no filter is used
    params: dict = {}
    if q:
        # % and _ are wildcards in ILIKE. Escape them so they are searched as normal characters.
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("(title ilike :q escape '\\' or description ilike :q escape '\\')")
        params["q"] = f"%{escaped}%"  # match the text anywhere, ignoring upper/lower case
    if category_id is not None:
        where.append("category_id = :category_id")
        params["category_id"] = category_id
    if division_id is not None:
        where.append("division_id = :division_id")
        params["division_id"] = division_id
    if district_id is not None:
        where.append("district_id = :district_id")
        params["district_id"] = district_id
    if area_id is not None:
        where.append("area_id = :area_id")
        params["area_id"] = area_id
    if remote is not None:
        where.append("is_remote = :remote")
        params["remote"] = remote
    # The user types taka but the database stores poisha (1 taka = 100 poisha).
    if min_budget_taka is not None:
        where.append("budget_poisha >= :min_budget")
        params["min_budget"] = min_budget_taka * 100
    if max_budget_taka is not None:
        where.append("budget_poisha <= :max_budget")
        params["max_budget"] = max_budget_taka * 100
    where_sql = " and ".join(where)  # a task must match every condition

    # Step 2: count all matches (ignoring the page), so the frontend knows how many pages exist.
    # v_job_browse is a view that only contains tasks open for applications: funded, not deleted,
    # deadline not passed, and not rejected by moderation.
    total = db.execute(text(f"select count(*) from gig.v_job_browse where {where_sql}"), params).scalar_one()
    # Step 3: fetch one page.
    # A sort order cannot be a bound value, so "sort" picks fixed SQL from the SORTS dictionary.
    rows = (
        db.execute(
            text(
                f"""select id, title, description, budget_poisha, duration_value, duration_unit,
                           deadline_at, is_remote, district_id, area_id, category_id, category_en,
                           area_en, district_en, proposals_bucket, created_at
                    from gig.v_job_browse
                    where {where_sql}
                    order by {SORTS[sort]}
                    limit :limit offset :offset"""
            ),
            # The filter values plus the page: skip "offset" rows, return at most "limit".
            {**params, "limit": limit, "offset": offset},
        )
        .mappings()
        .all()
    )
    # Step 4: turn each row into the shape the API returns (poisha to taka, short description).
    return {"items": [_task_summary(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def task_detail(db: Session, user_id: UUID, job_id: UUID) -> dict:
    """One open task with its skills and my application, if any. 404 if it is not open (any more)."""
    _act_as(db, user_id)
    row = (
        db.execute(
            text(
                """select id, title, description, budget_poisha, duration_value, duration_unit,
                          deadline_at, is_remote, district_id, area_id, category_id, category_en,
                          area_en, district_en, proposals_bucket, created_at
                   from gig.v_job_browse where id = :id"""
            ),
            {"id": job_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This task was not found or is no longer open")

    skills = db.execute(
        text(
            """select s.id, s.name_en as name
               from gig.job_skills js join gig.skills s on s.id = js.skill_id
               where js.job_id = :id order by s.name_en"""
        ),
        {"id": job_id},
    ).mappings().all()

    mine = (
        db.execute(
            text(
                """select id as application_id, status from gig.proposals
                   where job_id = :job and worker_user_id = :uid
                   order by created_at desc limit 1"""
            ),
            {"job": job_id, "uid": user_id},
        )
        .mappings()
        .first()
    )

    detail = _task_summary(row)
    detail["description"] = row["description"]
    detail["skills"] = [dict(s) for s in skills]
    detail["my_application"] = dict(mine) if mine else None
    return detail


# ---------- apply and withdraw ----------


def get_application(db: Session, user_id: UUID, application_id: UUID) -> dict:
    """One of my applications, with the message I sent."""
    _act_as(db, user_id)
    row = (
        db.execute(
            text(
                """select p.id as application_id, p.job_id, j.title as job_title, j.status as job_status,
                          p.cover_letter as message, j.budget_poisha as job_budget_poisha,
                          p.delivery_value, p.delivery_unit, p.status, p.rejection_reason,
                          p.created_at as applied_at, p.withdrawn_at
                   from gig.proposals p join gig.jobs j on j.id = p.job_id
                   where p.id = :id and p.worker_user_id = :uid and j.moderation_status IS DISTINCT FROM 'bad'"""
            ),
            {"id": application_id, "uid": user_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")

    return {
        "application_id": row["application_id"],
        "job_id": row["job_id"],
        "job_title": row["job_title"],
        "job_status": row["job_status"],
        "message": row["message"],
        "job_budget_taka": row["job_budget_poisha"] // 100,
        "delivery_value": row["delivery_value"],
        "delivery_unit": row["delivery_unit"],
        "status": row["status"],
        "rejection_reason": row["rejection_reason"],
        "applied_at": row["applied_at"],
        "withdrawn_at": row["withdrawn_at"],
        "can_withdraw": row["status"] == "pending",
    }


def apply_to_task(db: Session, user_id: UUID, job_id: UUID, data: ApplyRequest) -> dict:
    _act_as(db, user_id)
    job = (
        db.execute(
            text("select budget_poisha, duration_value, duration_unit from gig.v_job_browse where id = :id"),
            {"id": job_id},
        )
        .mappings()
        .first()
    )
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This task was not found or is no longer open")

    # Proposals retain the task budget as their amount for compatibility with the payment model.
    bid_poisha = job["budget_poisha"]
    delivery_value = data.delivery_value if data.delivery_value is not None else job["duration_value"]
    delivery_unit = data.delivery_unit if data.delivery_unit is not None else job["duration_unit"]

    try:
        application_id = db.execute(
            text(
                """select gig.apply_to_job(cast(:job as uuid), :message, cast(:bid as bigint),
                                           cast(:dv as integer), :du)"""
            ),
            {"job": str(job_id), "message": data.message, "bid": bid_poisha, "dv": delivery_value, "du": delivery_unit},
        ).scalar_one()
        db.commit()
    except DBAPIError as exc:
        db.rollback()
        _raise_for_db_error(exc)

    return get_application(db, user_id, application_id)


def withdraw_application(db: Session, user_id: UUID, application_id: UUID) -> dict:
    _act_as(db, user_id)
    try:
        db.execute(text("select gig.withdraw_proposal(cast(:id as uuid))"), {"id": str(application_id)})
        db.commit()
    except DBAPIError as exc:
        db.rollback()
        _raise_for_db_error(exc)

    return get_application(db, user_id, application_id)


# ---------- my applications ----------


def list_my_applications(
    db: Session, user_id: UUID, *, status_filter: str | None, limit: int, offset: int
) -> dict:
    _act_as(db, user_id)
    where = "worker_user_id = :uid AND NOT EXISTS (SELECT 1 FROM gig.jobs mj WHERE mj.id = job_id AND mj.moderation_status = 'bad')"
    params: dict = {"uid": user_id}
    if status_filter:
        where += " and proposal_status = :status"
        params["status"] = status_filter

    total = db.execute(text(f"select count(*) from gig.v_worker_applications where {where}"), params).scalar_one()
    rows = (
        db.execute(
            text(
                f"""select proposal_id, job_id, title, job_status, proposal_status,
                           budget_poisha, delivery_value, delivery_unit, applied_at, deadline_at, can_withdraw
                    from gig.v_worker_applications
                    where {where}
                    order by applied_at desc
                    limit :limit offset :offset"""
            ),
            {**params, "limit": limit, "offset": offset},
        )
        .mappings()
        .all()
    )
    items = [
        {
            "application_id": r["proposal_id"],
            "job_id": r["job_id"],
            "job_title": r["title"],
            "job_status": r["job_status"],
            "status": r["proposal_status"],
            "job_budget_taka": r["budget_poisha"] // 100,
            "delivery_value": r["delivery_value"],
            "delivery_unit": r["delivery_unit"],
            "applied_at": r["applied_at"],
            "deadline_at": r["deadline_at"],
            "can_withdraw": r["can_withdraw"],
        }
        for r in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}