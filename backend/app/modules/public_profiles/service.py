"""Public profiles: ratings, reviews and completed task history of a client or a gig worker.

Everything here only reads the database. Reviews are written by the reviews module (a teammate's
part); this file shows the ones that are visible (visible_at set, not hidden by staff).
"""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

# A task counts as completed once the client approved it and escrow released the money. In the payments
# module, job status 'completed' only means "delivered, waiting for approval", so it is not counted yet.
DONE = "('payment_released')"


def _short_name(full_name: str) -> str:
    """'Rahim Uddin' -> 'Rahim U.' (the same privacy rule the reviews module uses)."""
    parts = full_name.split()
    if not parts:
        return "GIG member"
    return parts[0] + (f" {parts[1][0]}." if len(parts) > 1 else "")


def _taka(poisha: int | None) -> int:
    return (poisha or 0) // 100


def _percent(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)}%" if whole else "—"


def _account(db: Session, user_id: UUID):
    return (
        db.execute(
            text(
                """select u.id, u.full_name, u.created_at, u.verification_status,
                          w.user_id is not null as is_worker, c.user_id is not null as is_client,
                          coalesce(w.bio, '') as bio,
                          coalesce(w.service_area_id, c.default_area_id) as area_id
                   from gig.users u
                   left join gig.gig_worker_profiles w on w.user_id = u.id
                   left join gig.client_profiles c on c.user_id = u.id
                   where u.id = :id and u.deleted_at is null and u.status = 'active'
                     and not exists (select 1 from gig.staff_roles s where s.user_id = u.id)"""
            ),
            {"id": user_id},
        )
        .mappings()
        .first()
    )


def _location(db: Session, area_id: int | None) -> str | None:
    if area_id is None:
        return None
    row = db.execute(
        text(
            """select a.name_en as area, d.name_en as district
               from gig.areas a join gig.districts d on d.id = a.district_id where a.id = :id"""
        ),
        {"id": area_id},
    ).mappings().first()
    return f"{row['area']}, {row['district']}" if row else None


def _rating(db: Session, user_id: UUID, role: str) -> dict:
    rows = db.execute(
        text(
            f"""select rating, count(*) as n from gig.reviews
                where {role}_user_id = :id and reviewee_role = :role
                  and visible_at is not null and hidden_at is null
                group by rating"""
        ),
        {"id": user_id, "role": role},
    ).all()
    stars = {star: 0 for star in (5, 4, 3, 2, 1)}
    for rating, n in rows:
        stars[int(rating)] = n
    count = sum(stars.values())
    average = round(sum(star * n for star, n in stars.items()) / count, 1) if count else None
    return {"average": average, "count": count, "stars": stars}


def _worker_stats(db: Session, user_id: UUID) -> list[dict]:
    row = db.execute(
        text(
            f"""select count(*) as done,
                       count(*) filter (where j.due_at is not null) as timed,
                       count(*) filter (where j.due_at is not null and j.completed_at <= j.due_at) as on_time,
                       count(distinct j.client_user_id) as clients,
                       count(distinct j.client_user_id) filter (where j.client_user_id in (
                           select client_user_id from gig.jobs
                           where hired_worker_user_id = :id and status in {DONE}
                           group by client_user_id having count(*) > 1)) as repeat_clients,
                       min(p.bid_poisha) as lowest_price
                from gig.jobs j join gig.proposals p on p.id = j.hired_proposal_id
                where j.hired_worker_user_id = :id and j.status in {DONE} and j.deleted_at is null"""
        ),
        {"id": user_id},
    ).mappings().one()
    return [
        {"label": "Completed tasks", "value": str(row["done"])},
        {"label": "On-time delivery", "value": _percent(row["on_time"], row["timed"])},
        {"label": "Repeat clients", "value": _percent(row["repeat_clients"], row["clients"])},
        {"label": "Starting price", "value": f"৳ {_taka(row['lowest_price']):,}" if row["lowest_price"] else "—"},
    ]


def _client_stats(db: Session, user_id: UUID) -> list[dict]:
    row = db.execute(
        text(
            f"""select count(*) as posted,
                       count(*) filter (where status in {DONE}) as done,
                       count(*) filter (where status not in ('posted', 'cancelled')) as funded,
                       count(*) filter (where hired_proposal_id is not null) as hired,
                       avg(budget_poisha) as avg_budget
                from gig.jobs
                where client_user_id = :id and deleted_at is null
                  and moderation_status is distinct from 'bad'"""
        ),
        {"id": user_id},
    ).mappings().one()
    return [
        {"label": "Tasks posted", "value": str(row["posted"])},
        {"label": "Tasks completed", "value": str(row["done"])},
        {"label": "Hire rate", "value": _percent(row["hired"], row["funded"])},
        {"label": "Average budget", "value": f"৳ {_taka(int(row['avg_budget'])):,}" if row["avg_budget"] else "—"},
    ]


def _completed_tasks(db: Session, user_id: UUID, role: str, limit: int = 5) -> tuple[list[dict], int]:
    owner = "hired_worker_user_id" if role == "worker" else "client_user_id"
    where = f"j.{owner} = :id and j.status in {DONE} and j.deleted_at is null"
    total = db.execute(text(f"select count(*) from gig.jobs j where {where}"), {"id": user_id}).scalar_one()
    rows = db.execute(
        text(
            f"""select j.id, j.title, c.name_en as category, coalesce(p.bid_poisha, j.budget_poisha) as amount,
                       coalesce(j.completed_at, j.status_changed_at) as completed_at
                from gig.jobs j
                left join gig.categories c on c.id = j.category_id
                left join gig.proposals p on p.id = j.hired_proposal_id
                where {where}
                order by completed_at desc nulls last
                limit :limit"""
        ),
        {"id": user_id, "limit": limit},
    ).mappings().all()
    items = [
        {
            "job_id": r["id"],
            "title": r["title"],
            "category": r["category"],
            "amount_taka": _taka(r["amount"]),
            "completed_at": r["completed_at"],
        }
        for r in rows
    ]
    return items, total


def _skills(db: Session, user_id: UUID) -> list[dict]:
    rows = db.execute(
        text(
            """select s.id, s.name_en as name from gig.worker_skills ws
               join gig.skills s on s.id = ws.skill_id
               where ws.worker_user_id = :id order by ws.created_at, s.id"""
        ),
        {"id": user_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def _portfolio(db: Session, user_id: UUID) -> list[dict]:
    rows = db.execute(
        text(
            """select p.id, p.title, p.description, c.name_en as category, p.external_url as link
               from gig.worker_portfolio_items p left join gig.categories c on c.id = p.category_id
               where p.worker_user_id = :id order by p.sort_order, p.created_at limit 6"""
        ),
        {"id": user_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def list_reviews(db: Session, user_id: UUID, role: str, *, limit: int, offset: int) -> dict:
    """Visible reviews this person received as a worker or as a client, newest first."""
    reviewer = "client" if role == "worker" else "worker"
    where = f"""r.{role}_user_id = :id and r.reviewee_role = :role
                and r.visible_at is not null and r.hidden_at is null"""
    params = {"id": user_id, "role": role}
    total = db.execute(text(f"select count(*) from gig.reviews r where {where}"), params).scalar_one()
    rows = db.execute(
        text(
            f"""select r.id, r.rating, r.comment, r.visible_at, j.title as job_title, ru.full_name as reviewer,
                       coalesce((select array_agg(t.label_en order by t.sort_order)
                                 from gig.review_tag_links l
                                 join gig.review_tags t on t.code = l.tag_code and t.for_role = l.reviewee_role
                                 where l.review_id = r.id), '{{}}') as tags
                from gig.reviews r
                join gig.jobs j on j.id = r.job_id
                join gig.users ru on ru.id = r.{reviewer}_user_id
                where {where}
                order by r.visible_at desc
                limit :limit offset :offset"""
        ),
        {**params, "limit": limit, "offset": offset},
    ).mappings().all()
    items = [
        {
            "id": r["id"],
            "rating": r["rating"],
            "comment": r["comment"],
            "tags": list(r["tags"]),
            "reviewer_name": _short_name(r["reviewer"]),
            "job_title": r["job_title"],
            "posted_at": r["visible_at"],
        }
        for r in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def _require_role(account, user_id: UUID, role: str | None) -> str:
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This profile was not found")
    roles = [r for r, has in (("worker", account["is_worker"]), ("client", account["is_client"])) if has]
    if not roles:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This profile was not found")
    if role is None:
        return roles[0]  # workers are shown as workers first
    if role not in roles:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"This person has no {role} profile")
    return role


def get_profile(db: Session, viewer_id: UUID, user_id: UUID, role: str | None) -> dict:
    account = _account(db, user_id)
    role = _require_role(account, user_id, role)
    tasks, tasks_total = _completed_tasks(db, user_id, role)
    worker = role == "worker"
    return {
        "user_id": account["id"],
        "full_name": account["full_name"],
        "role": role,
        "roles": [r for r, has in (("worker", account["is_worker"]), ("client", account["is_client"])) if has],
        "verified": account["verification_status"] == "verified",
        "member_since": account["created_at"],
        "location": _location(db, account["area_id"]),
        "bio": account["bio"] if worker else "",
        "skills": _skills(db, user_id) if worker else [],
        "rating": _rating(db, user_id, role),
        "stats": _worker_stats(db, user_id) if worker else _client_stats(db, user_id),
        "portfolio": _portfolio(db, user_id) if worker else [],
        "completed_tasks": tasks,
        "completed_total": tasks_total,
        "reviews": list_reviews(db, user_id, role, limit=5, offset=0),
        "is_me": viewer_id == user_id,
    }


def get_reviews(db: Session, user_id: UUID, role: str, *, limit: int, offset: int) -> dict:
    _require_role(_account(db, user_id), user_id, role)
    return list_reviews(db, user_id, role, limit=limit, offset=offset)
