"""Activity history: one timeline of everything a member did on GIG, as a client and as a worker.

Nothing new is stored: each event comes from a date the app already keeps (jobs, escrows, proposals,
reviews, reports, blocks, identity checks). Money events use what escrow actually moved.
"""

from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

GROUPS = ("client", "worker", "payments", "reviews", "safety", "account")

REPORT_REASONS = {
    "harassment": "harassment",
    "scam": "a scam or off-platform payment",
    "fake_profile": "a fake profile",
    "inappropriate_content": "inappropriate content",
    "other": "another problem",
}

# One row per event: at, kind, grp, title, detail, amount (poisha), link.
# 'completed' jobs are delivered and waiting for approval; payment happens at escrow settled_at.
EVENTS = """
with events (at, kind, grp, title, detail, amount, link) as (
    -- as a client
    select j.created_at, 'job_posted', 'client', 'You posted "' || j.title || '"', null, j.budget_poisha,
           '/client/jobs/' || j.id || '/applicants'
      from gig.jobs j where j.client_user_id = :me and j.deleted_at is null
    union all
    select j.hired_at, 'hired_worker', 'client', 'You hired ' || w.full_name || ' for "' || j.title || '"', null,
           coalesce(e.agreed_price_poisha, p.bid_poisha), '/payments/jobs/' || j.id || '/escrow'
      from gig.jobs j join gig.users w on w.id = j.hired_worker_user_id
      left join gig.escrows e on e.job_id = j.id left join gig.proposals p on p.id = j.hired_proposal_id
     where j.client_user_id = :me and j.hired_at is not null
    union all
    select j.completed_at, 'work_delivered', 'client', 'Work delivered for "' || j.title || '"',
           'Check it and approve to release the payment', null, '/payments/jobs/' || j.id || '/escrow'
      from gig.jobs j where j.client_user_id = :me and j.completed_at is not null
    union all
    select j.status_changed_at, 'job_cancelled', 'client', 'You cancelled "' || j.title || '"', j.cancellation_reason,
           null, null
      from gig.jobs j where j.client_user_id = :me and j.status = 'cancelled'
    union all
    select e.funded_at, 'job_funded', 'payments', 'You funded "' || j.title || '"', 'The money is held safely in escrow',
           e.deposited_poisha, '/payments/jobs/' || j.id || '/escrow'
      from gig.escrows e join gig.jobs j on j.id = e.job_id where e.client_user_id = :me and e.funded_at is not null
    union all
    select e.settled_at, 'payment_released', 'payments', 'You approved "' || j.title || '" and released the payment',
           null, e.agreed_price_poisha, '/payments/jobs/' || j.id || '/escrow'
      from gig.escrows e join gig.jobs j on j.id = e.job_id
     where e.client_user_id = :me and e.settled_at is not null and j.status = 'payment_released'
    union all
    select e.settled_at, 'refunded', 'payments', 'Refund for "' || j.title || '"', 'Returned from escrow',
           e.refunded_poisha, '/payments/jobs/' || j.id || '/escrow'
      from gig.escrows e join gig.jobs j on j.id = e.job_id
     where e.client_user_id = :me and e.settled_at is not null and j.status = 'cancelled' and e.refunded_poisha > 0

    -- as a worker
    union all
    select p.created_at, 'applied', 'worker', 'You applied to "' || j.title || '"', null, p.bid_poisha,
           '/tasks/' || j.id
      from gig.proposals p join gig.jobs j on j.id = p.job_id where p.worker_user_id = :me
    union all
    select p.withdrawn_at, 'application_withdrawn', 'worker', 'You withdrew your application to "' || j.title || '"',
           null, null, null
      from gig.proposals p join gig.jobs j on j.id = p.job_id where p.worker_user_id = :me and p.withdrawn_at is not null
    union all
    select p.rejected_at, 'not_selected', 'worker', '"' || j.title || '" went to another worker', null, null, null
      from gig.proposals p join gig.jobs j on j.id = p.job_id where p.worker_user_id = :me and p.rejected_at is not null
    union all
    select j.hired_at, 'got_hired', 'worker', 'You were hired for "' || j.title || '"', 'by ' || c.full_name,
           coalesce(e.agreed_price_poisha, p.bid_poisha), '/payments/jobs/' || j.id || '/escrow'
      from gig.jobs j join gig.users c on c.id = j.client_user_id
      left join gig.escrows e on e.job_id = j.id left join gig.proposals p on p.id = j.hired_proposal_id
     where j.hired_worker_user_id = :me and j.hired_at is not null
    union all
    select j.started_at, 'work_started', 'worker', 'You started work on "' || j.title || '"', null, null,
           '/payments/jobs/' || j.id || '/escrow'
      from gig.jobs j where j.hired_worker_user_id = :me and j.started_at is not null
    union all
    select j.completed_at, 'work_submitted', 'worker', 'You delivered "' || j.title || '"',
           'Waiting for the client to approve', null, '/payments/jobs/' || j.id || '/escrow'
      from gig.jobs j where j.hired_worker_user_id = :me and j.completed_at is not null
    union all
    select e.settled_at, 'got_paid', 'payments', 'You were paid for "' || j.title || '"', 'After GIG''s commission',
           e.released_to_worker_poisha, '/payments/jobs/' || j.id || '/escrow'
      from gig.escrows e join gig.jobs j on j.id = e.job_id
     where j.hired_worker_user_id = :me and e.settled_at is not null and j.status = 'payment_released'

    -- reviews
    union all
    select r.created_at, 'review_given', 'reviews', 'You reviewed ' || o.full_name, r.rating || ' out of 5 stars',
           null, '/profiles/' || o.id
      from gig.reviews r
      join gig.users o on o.id = case r.reviewer_role when 'client' then r.worker_user_id else r.client_user_id end
     where (r.reviewer_role = 'client' and r.client_user_id = :me) or (r.reviewer_role = 'worker' and r.worker_user_id = :me)
    union all
    select r.visible_at, 'review_received', 'reviews', o.full_name || ' reviewed you', r.rating || ' out of 5 stars',
           null, '/profiles/' || cast(:me as text) || '?role=' || r.reviewee_role
      from gig.reviews r
      join gig.users o on o.id = case r.reviewer_role when 'client' then r.client_user_id else r.worker_user_id end
     where ((r.reviewee_role = 'client' and r.client_user_id = :me) or (r.reviewee_role = 'worker' and r.worker_user_id = :me))
       and r.visible_at is not null and r.hidden_at is null

    -- safety
    union all
    select ur.created_at, 'report_filed', 'safety', 'You reported ' || o.full_name, ur.reason, null, '/profiles/' || o.id
      from gig.user_reports ur join gig.users o on o.id = ur.reported_user_id where ur.reporter_user_id = :me
    union all
    select ur.handled_at, 'report_closed', 'safety', 'An admin reviewed your report about ' || o.full_name,
           case ur.status when 'resolved' then 'Action was taken' else 'No action was needed' end, null, null
      from gig.user_reports ur join gig.users o on o.id = ur.reported_user_id
     where ur.reporter_user_id = :me and ur.handled_at is not null
    union all
    select b.created_at, 'blocked', 'safety', 'You blocked ' || o.full_name, null, null, null
      from gig.user_blocks b join gig.users o on o.id = b.blocked_user_id where b.blocker_user_id = :me

    -- account
    union all
    select u.created_at, 'joined', 'account', 'You joined GIG', null, null, null from gig.users u where u.id = :me
    union all
    select v.created_at, 'verification_submitted', 'account', 'You sent your ID for verification', null, null, null
      from gig.identity_verifications v where v.user_id = :me
    union all
    select v.reviewed_at, 'verification_' || v.status, 'account',
           case v.status when 'verified' then 'An admin verified your identity'
                         else 'An admin asked you to verify again' end,
           v.rejection_note, null, null
      from gig.identity_verifications v where v.user_id = :me and v.reviewed_at is not null
)
"""


def _range(start: date | None, end: date | None) -> tuple[str, dict]:
    """Dates are Dhaka calendar days; 'to' includes the whole day."""
    where, params = ["at is not null"], {}
    if start is not None:
        where.append("at >= cast(:start as timestamp) at time zone 'Asia/Dhaka'")
        params["start"] = start
    if end is not None:
        where.append("at < (cast(:end as timestamp) + interval '1 day') at time zone 'Asia/Dhaka'")
        params["end"] = end
    return " and ".join(where), params


def activity(db: Session, me: UUID, *, group: str | None, start: date | None, end: date | None,
             limit: int, offset: int) -> dict:
    where, params = _range(start, end)
    params |= {"me": me, "limit": limit, "offset": offset}

    counts = {key: 0 for key in GROUPS}
    for key, count in db.execute(text(f"{EVENTS} select grp, count(*) from events where {where} group by grp"), params):
        counts[key] = count

    if group is not None:
        where += " and grp = :grp"
        params["grp"] = group
    rows = db.execute(
        text(f"{EVENTS} select * from events where {where} order by at desc, kind limit :limit offset :offset"), params
    ).mappings().all()

    items = []
    for r in rows:
        detail = r["detail"]
        if r["kind"] == "report_filed":
            detail = f"For {REPORT_REASONS.get(detail, 'a problem')}"
        items.append({
            "at": r["at"],
            "kind": r["kind"],
            "group": r["grp"],
            "title": r["title"],
            "detail": detail,
            "amount_taka": r["amount"] // 100 if r["amount"] is not None else None,
            "link": r["link"],
        })
    total = counts[group] if group is not None else sum(counts.values())
    return {"items": items, "total": total, "limit": limit, "offset": offset, "counts": counts}
