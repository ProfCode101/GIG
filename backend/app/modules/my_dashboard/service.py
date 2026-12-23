"""Builds the worker dashboard from the existing jobs, proposals, escrows, reviews and profile tables.

Ratings and on-time delivery use the same rules as the public profile, so the two pages always agree.
"""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.public_profiles.service import DONE, _location, _rating, _worker_stats

DHAKA = timezone(timedelta(hours=6))  # months are counted in Bangladesh time
CHART_MONTHS = 4
ACTIVE = ("assigned", "in_progress", "completed", "disputed")  # hired and not yet paid out
APPLICATION_LIMIT = 10

ACCOUNT_SQL = """
    select u.id, u.full_name, u.verification_status, coalesce(w.bio, '') as bio, w.service_area_id,
           (select count(*) from gig.worker_skills s where s.worker_user_id = u.id) as skills,
           (select count(*) from gig.worker_portfolio_items p where p.worker_user_id = u.id) as portfolio
    from gig.users u join gig.gig_worker_profiles w on w.user_id = u.id
    where u.id = :id
"""

# what each finished job paid: the money released from escrow, or the agreed price when it was settled elsewhere
EARNED_SQL = f"""
    select coalesce(e.settled_at, j.completed_at, j.status_changed_at) as at,  -- the month the money was released
           coalesce(nullif(e.released_to_worker_poisha, 0), hp.bid_poisha, 0) as amount
    from gig.jobs j
    left join gig.escrows e on e.job_id = j.id
    left join gig.proposals hp on hp.id = j.hired_proposal_id
    where j.hired_worker_user_id = :id and j.status in {DONE} and j.deleted_at is null
"""

ACTIVE_SQL = """
    select j.id, j.title, j.status, j.is_remote, a.name_en as area, j.duration_value, j.duration_unit,
           coalesce(e.agreed_price_poisha, e.held_poisha, hp.bid_poisha, 0) as secured,
           coalesce(j.due_at, j.deadline_at) as due_at,
           c.id as client_id, c.full_name as client_name, c.verification_status as client_status
    from gig.jobs j
    join gig.users c on c.id = j.client_user_id
    left join gig.areas a on a.id = j.area_id
    left join gig.escrows e on e.job_id = j.id
    left join gig.proposals hp on hp.id = j.hired_proposal_id
    where j.hired_worker_user_id = :id and j.status = any(:active) and j.deleted_at is null
    order by coalesce(j.due_at, j.deadline_at) nulls last
"""

APPLICATIONS_SQL = f"""
    select p.id, j.id as job_id, j.title, j.is_remote, a.name_en as area, j.duration_value, j.duration_unit,
           p.bid_poisha, p.status, p.rejection_reason, p.created_at
    from gig.proposals p
    join gig.jobs j on j.id = p.job_id
    left join gig.areas a on a.id = j.area_id
    where p.worker_user_id = :id and p.status <> 'withdrawn' and j.deleted_at is null
      and not (p.status = 'accepted' and j.status in {DONE})  -- finished work shows in earnings instead
    order by (p.status = 'pending') desc, p.created_at desc
    limit :limit
"""


def _month_key(at: datetime) -> tuple[int, int]:
    local = at.astimezone(DHAKA)
    return local.year, local.month


def _previous(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def _earnings(db: Session, user_id: UUID, now: datetime) -> tuple[dict, list[dict]]:
    by_month: dict[tuple[int, int], int] = {}
    total = 0
    for at, amount in db.execute(text(EARNED_SQL), {"id": user_id}).all():
        total += amount
        if at is not None:
            key = _month_key(at)
            by_month[key] = by_month.get(key, 0) + amount

    this = _month_key(now)
    last = _previous(*this)
    months = [this]
    while len(months) < CHART_MONTHS:
        months.insert(0, _previous(*months[0]))

    this_month, last_month = by_month.get(this, 0), by_month.get(last, 0)
    change = round((this_month - last_month) * 100 / last_month) if last_month else None
    chart = [
        {"month": datetime(y, m, 1).strftime("%b %Y"), "amount_taka": by_month.get((y, m), 0) // 100}
        for y, m in months
    ]
    return {
        "this_month_taka": this_month // 100,
        "last_month_taka": last_month // 100,
        "change_percent": change,
        "total_taka": total // 100,
    }, chart


def _profile_card(db: Session, account) -> dict:
    checks = [
        ("a short bio", bool(account["bio"].strip())),
        ("your area", account["service_area_id"] is not None),
        ("your skills", account["skills"] > 0),
        ("a portfolio project", account["portfolio"] > 0),
        ("identity verification", account["verification_status"] == "verified"),
    ]
    done = sum(1 for _, ok in checks if ok)
    return {
        "user_id": account["id"],
        "full_name": account["full_name"],
        "verified": account["verification_status"] == "verified",
        "location": _location(db, account["service_area_id"]),
        "completeness_percent": done * 100 // len(checks),
        "missing": [name for name, ok in checks if not ok],
    }


def worker_dashboard(db: Session, user_id: UUID, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    account = db.execute(text(ACCOUNT_SQL), {"id": user_id}).mappings().first()
    if account is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only workers have a worker dashboard")

    earnings, chart = _earnings(db, user_id, now)
    active = db.execute(text(ACTIVE_SQL), {"id": user_id, "active": list(ACTIVE)}).mappings().all()
    applications = db.execute(
        text(APPLICATIONS_SQL), {"id": user_id, "limit": APPLICATION_LIMIT}
    ).mappings().all()
    pending = db.execute(
        text("select count(*) from gig.proposals where worker_user_id = :id and status = 'pending'"), {"id": user_id}
    ).scalar_one()
    rating = _rating(db, user_id, "worker")
    stats = {s["label"]: s["value"] for s in _worker_stats(db, user_id)}

    earnings["pending_in_escrow_taka"] = sum(r["secured"] for r in active) // 100
    due_dates = [r["due_at"] for r in active if r["due_at"] is not None]
    return {
        "earnings": earnings,
        "earnings_by_month": chart,
        "active_work": [
            {
                "job_id": r["id"], "title": r["title"], "status": r["status"], "is_remote": r["is_remote"],
                "area": r["area"], "duration_value": r["duration_value"], "duration_unit": r["duration_unit"],
                "secured_taka": r["secured"] // 100, "due_at": r["due_at"],
                "client": {"user_id": r["client_id"], "full_name": r["client_name"],
                           "verified": r["client_status"] == "verified"},
            }
            for r in active
        ],
        "next_delivery_at": min(due_dates) if due_dates else None,
        "applications": [
            {
                "id": r["id"], "job_id": r["job_id"], "title": r["title"], "is_remote": r["is_remote"],
                "area": r["area"], "duration_value": r["duration_value"], "duration_unit": r["duration_unit"],
                "bid_taka": r["bid_poisha"] // 100, "status": r["status"],
                "rejection_reason": r["rejection_reason"], "applied_at": r["created_at"],
            }
            for r in applications
        ],
        "pending_applications": pending,
        "profile": _profile_card(db, account),
        "reputation": {
            "rating_average": rating["average"],
            "rating_count": rating["count"],
            "completed_projects": int(stats["Completed tasks"]),
            "on_time_delivery": stats["On-time delivery"],
        },
    }
