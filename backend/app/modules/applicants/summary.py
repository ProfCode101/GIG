"""The top of the client's "My jobs" page: a few numbers, the money held in escrow and what happened lately.

Everything is read from the existing jobs, proposals, escrows and reviews tables, nothing is stored.
"""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

# 'completed' is the payments module's "delivered, waiting for your approval": the money is still in escrow
ACTIVE = ("funded", "assigned", "in_progress", "completed", "disputed")
WORKING = ("assigned", "in_progress", "completed", "disputed")
DONE = ("payment_released",)  # approved, and escrow released the money

NUMBERS_SQL = """
    select
      count(*) filter (where j.status = any(:active)) as active,
      count(*) filter (where j.status = 'funded') as funded,
      count(*) filter (where j.status = any(:working)) as working,
      count(*) as posted,
      count(*) filter (where j.status = any(:done)) as completed,
      coalesce(sum(case when j.status = any(:done)
                        then coalesce(e.deposited_poisha - e.refunded_poisha, hp.bid_poisha, 0) end), 0) as spent
    from gig.jobs j
    left join gig.escrows e on e.job_id = j.id
    left join gig.proposals hp on hp.job_id = j.id and hp.status = 'accepted'
    where j.client_user_id = :uid and j.deleted_at is null
"""

PROPOSALS_SQL = """
    select j.id, j.title, count(p.id) as pending
    from gig.jobs j join gig.proposals p on p.job_id = j.id and p.status = 'pending'
        and not gig.users_blocked(p.worker_user_id, p.client_user_id)
    where j.client_user_id = :uid and j.deleted_at is null
    group by j.id, j.title, j.created_at
    order by count(p.id) desc, j.created_at desc
"""

ESCROW_SQL = """
    select j.id, j.title, e.held_poisha
    from gig.jobs j join gig.escrows e on e.job_id = j.id
    where j.client_user_id = :uid and j.deleted_at is null and e.held_poisha > 0
      and j.status = any(:active)
    order by e.funded_at desc nulls last
"""

# one row per thing that happened, newest first
ACTIVITY_SQL = """
    select * from (
      select p.created_at as at, 'proposal' as kind, w.full_name as person, j.title, j.id as job_id
        from gig.proposals p join gig.jobs j on j.id = p.job_id join gig.users w on w.id = p.worker_user_id
       where j.client_user_id = :uid and j.deleted_at is null
         and not gig.users_blocked(p.worker_user_id, j.client_user_id)
      union all
      select j.hired_at, 'hired', w.full_name, j.title, j.id
        from gig.jobs j join gig.users w on w.id = j.hired_worker_user_id
       where j.client_user_id = :uid and j.deleted_at is null and j.hired_at is not null
      union all
      select e.funded_at, 'funded', null, j.title, j.id
        from gig.escrows e join gig.jobs j on j.id = e.job_id
       where j.client_user_id = :uid and j.deleted_at is null and e.funded_at is not null
      union all
      select j.completed_at, 'completed', null, j.title, j.id
        from gig.jobs j
       where j.client_user_id = :uid and j.deleted_at is null and j.completed_at is not null
      union all
      select r.visible_at, 'review', w.full_name, j.title, j.id
        from gig.reviews r join gig.jobs j on j.id = r.job_id join gig.users w on w.id = r.worker_user_id
       where r.client_user_id = :uid and r.reviewer_role = 'worker'
         and r.visible_at is not null and r.visible_at <= now() and r.hidden_at is null
    ) a
    where a.at is not null
    order by a.at desc
    limit :limit
"""


def _first_name(full_name: str | None) -> str:
    return (full_name or "Someone").split()[0]


def _activity_text(row) -> str:
    name, title = _first_name(row["person"]), row["title"]
    return {
        "proposal": f"{name} sent a proposal for {title}",
        "hired": f"You hired {name} for {title}",
        "funded": f"{title}: escrow funded",
        "completed": f"Work delivered for {title}",  # job.completed_at is when the worker delivered
        "review": f"{name} left you a review for {title}",
    }[row["kind"]]


def client_summary(db: Session, user_id: UUID, *, activity_limit: int = 6) -> dict:
    params = {"uid": user_id, "active": list(ACTIVE), "working": list(WORKING), "done": list(DONE)}
    numbers = db.execute(text(NUMBERS_SQL), params).mappings().one()
    proposals = db.execute(text(PROPOSALS_SQL), params).mappings().all()
    escrow = db.execute(text(ESCROW_SQL), params).mappings().all()
    activity = db.execute(text(ACTIVITY_SQL), {**params, "limit": activity_limit}).mappings().all()

    return {
        "active_projects": numbers["active"],
        "funded_projects": numbers["funded"],
        "in_progress_projects": numbers["working"],
        "tasks_posted": numbers["posted"],
        "tasks_completed": numbers["completed"],
        "spent_taka": int(numbers["spent"]) // 100,
        "new_proposals": sum(r["pending"] for r in proposals),
        "busiest_job": (
            {"job_id": proposals[0]["id"], "title": proposals[0]["title"], "pending": proposals[0]["pending"]}
            if proposals else None
        ),
        "in_escrow_taka": sum(r["held_poisha"] for r in escrow) // 100,
        "escrow_jobs": [{"job_id": r["id"], "title": r["title"], "amount_taka": r["held_poisha"] // 100}
                        for r in escrow],
        "activity": [{"at": r["at"], "kind": r["kind"], "text": _activity_text(r), "job_id": r["job_id"]}
                     for r in activity],
    }
