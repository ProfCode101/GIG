"""Notifications: list mine, count the unread ones, mark them as read, and choose email alerts.

Notifications are created by the database function gig.notify(). Some database functions call it
themselves (a new application, a verification decision); Python code calls it through notify()
below. gig.notify() also queues an email delivery when the user's preferences ask for one;
delivery.py sends those emails.
"""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

# notification type code -> (title, message). {job} is replaced by the task title.
MESSAGES: dict[str, tuple[str, str]] = {
    "proposal_received": ("New application", 'A worker applied to "{job}".'),
    "proposal_rejected": ("Application not selected", 'Your application for "{job}" was not selected.'),
    "hired": ("You were accepted", 'You were accepted for "{job}".'),
    "job_funded": ("Payment held in escrow", 'The payment for "{job}" is now held safely in escrow.'),
    "start_reminder": ("Time to start", 'Remember to start working on "{job}".'),
    "worker_no_show_refund": ("Task cancelled", 'The worker did not start "{job}", so your payment is being refunded.'),
    "marked_in_progress": ("Work started", 'The worker started "{job}".'),
    "delivery_submitted": ("Work delivered", 'Work was delivered for "{job}". Please check it.'),
    "revision_requested": ("Changes requested", 'The client asked for changes on "{job}".'),
    "auto_release_warning": ("Payment will be released soon", 'The payment for "{job}" will be released automatically soon.'),
    "payment_released": ("Payment released", 'The payment for "{job}" has been released.'),
    "hire_window_ending": ("Choose a worker soon", 'The time to choose a worker for "{job}" is ending.'),
    "job_expired_refund": ("Task expired", 'Nobody was accepted for "{job}", so your payment is being refunded.'),
    "job_cancelled": ("Task cancelled", '"{job}" was cancelled.'),
    "refund_sent": ("Refund sent", 'Your refund for "{job}" was sent.'),
    "payout_sent": ("Payout sent", "Your payout was sent."),
    "payout_failed": ("Payout failed", "Your payout could not be completed."),
    "dispute_opened": ("Dispute opened", 'A dispute was opened for "{job}".'),
    "dispute_decision": ("Dispute decided", 'A decision was made on the dispute for "{job}".'),
    "report_received": ("Report received", 'We received your report about "{job}".'),
    "verification_result": ("Verification update", "Your identity verification has a new result."),
    "review_received": ("New review", 'You received a review for "{job}".'),
    "review_reminder": ("Leave a review", 'How did "{job}" go? Leave a review.'),
    "new_message": ("New message", 'You have a new message about "{job}".'),
    "password_changed": ("Password changed", "Your password was changed."),
    "account_locked": ("Account locked", "Your account was locked."),
}
DEFAULT_MESSAGE = ("Notification", "You have a new update.")


# ---------- create ----------


def notify(
    db: Session,
    user_id: UUID,
    type_code: str,
    *,
    job_id: UUID | None = None,
    entity_type: str | None = None,
    entity_id: UUID | None = None,
    dedupe: str | None = None,
    send_email: bool = True,
) -> None:
    """Add a notification to the user's bell, and queue its email if their preferences ask for one.

    Does not commit: it becomes part of the caller's transaction, so the notification exists only
    if the action it describes was saved. A repeated dedupe key is ignored.
    send_email=False is for actions that already send their own email (it needs a dedupe key).
    """
    if not send_email and dedupe is None:
        raise ValueError("send_email=False needs a dedupe key")
    db.execute(
        text(
            """select gig.notify(cast(:user as uuid), :kind, cast(:job as uuid), :etype,
                                 cast(:entity as uuid), '{}'::jsonb, :dedupe)"""
        ),
        {
            "user": str(user_id),
            "kind": type_code,
            "job": str(job_id) if job_id else None,
            "etype": entity_type,
            "entity": str(entity_id) if entity_id else None,
            "dedupe": dedupe,
        },
    )
    if not send_email:
        db.execute(
            text(
                """update gig.notification_deliveries
                   set status = 'skipped', last_error = 'This action sends its own email'
                   where status = 'pending'
                     and notification_id = (select id from gig.notifications where dedupe_key = :dedupe)"""
            ),
            {"dedupe": dedupe},
        )


def render(type_code: str, job_title: str | None) -> tuple[str, str]:
    """The (title, message) a person reads for one notification."""
    title, template = MESSAGES.get(type_code, DEFAULT_MESSAGE)
    return title, template.format(job=job_title or "your task")


# ---------- small helpers ----------


def _act_as(db: Session, user_id: UUID) -> None:
    """Tell the database who is calling. Its security rules read this."""
    db.execute(text("select set_config('app.user_id', :uid, true)"), {"uid": str(user_id)})


def _unread_count(db: Session, user_id: UUID) -> int:
    return db.execute(
        text("select count(*) from gig.notifications where user_id = :uid and read_at is null"),
        {"uid": user_id},
    ).scalar_one()


def _notification_out(row) -> dict:
    title, message = render(row["type_code"], row["job_title"])
    return {
        "id": row["id"],
        "type": row["type_code"],
        "category": row["category"],
        "title": title,
        "message": message,
        "job_id": row["job_id"],
        "is_read": row["read_at"] is not None,
        "created_at": row["created_at"],
    }


# ---------- read ----------


def list_notifications(db: Session, user_id: UUID, *, unread_only: bool, limit: int, offset: int) -> dict:
    _act_as(db, user_id)
    where = "n.user_id = :uid" + (" and n.read_at is null" if unread_only else "")

    total = db.execute(text(f"select count(*) from gig.notifications n where {where}"), {"uid": user_id}).scalar_one()
    rows = (
        db.execute(
            text(
                f"""select n.id, n.type_code, nt.category, n.job_id, j.title as job_title, n.read_at, n.created_at
                    from gig.notifications n
                    join gig.notification_types nt on nt.code = n.type_code
                    left join gig.jobs j on j.id = n.job_id
                    where {where}
                    order by n.created_at desc, n.id desc
                    limit :limit offset :offset"""
            ),
            {"uid": user_id, "limit": limit, "offset": offset},
        )
        .mappings()
        .all()
    )
    return {
        "items": [_notification_out(r) for r in rows],
        "total": total,
        "unread_count": _unread_count(db, user_id),
        "limit": limit,
        "offset": offset,
    }


def unread_count(db: Session, user_id: UUID) -> dict:
    _act_as(db, user_id)
    return {"unread_count": _unread_count(db, user_id)}


# ---------- mark as read ----------


def mark_read(db: Session, user_id: UUID, notification_id: UUID) -> dict:
    """Mark one notification as read. Doing it twice is fine."""
    _act_as(db, user_id)
    db.execute(
        text("update gig.notifications set read_at = now() where id = :id and user_id = :uid and read_at is null"),
        {"id": notification_id, "uid": user_id},
    )
    exists = db.execute(
        text("select 1 from gig.notifications where id = :id and user_id = :uid"),
        {"id": notification_id, "uid": user_id},
    ).first()
    if exists is None:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found")

    count = _unread_count(db, user_id)  # counted before the commit, while the database still knows who I am
    db.commit()
    return {"unread_count": count}


def mark_all_read(db: Session, user_id: UUID) -> dict:
    _act_as(db, user_id)
    db.execute(
        text("update gig.notifications set read_at = now() where user_id = :uid and read_at is null"),
        {"uid": user_id},
    )
    count = _unread_count(db, user_id)
    db.commit()
    return {"unread_count": count}

# ---------- email preferences ----------
# Mandatory types (money, account and safety events) always follow their default and cannot be changed.
# For the others, a row in notification_preferences overrides the type's default. gig.notify() reads
# the same rows when it decides whether to queue an email.


def list_preferences(db: Session, user_id: UUID) -> dict:
    rows = (
        db.execute(
            text(
                """select nt.code, nt.category, nt.mandatory,
                          case when nt.mandatory then nt.default_email
                               else coalesce(p.enabled, nt.default_email) end as email_enabled
                   from gig.notification_types nt
                   left join gig.notification_preferences p
                          on p.type_code = nt.code and p.user_id = :uid and p.channel = 'email'
                   order by nt.mandatory, nt.category, nt.code"""
            ),
            {"uid": user_id},
        )
        .mappings()
        .all()
    )
    return {
        "items": [
            {
                "type": r["code"],
                "category": r["category"],
                "title": MESSAGES.get(r["code"], DEFAULT_MESSAGE)[0],
                "mandatory": r["mandatory"],
                "email_enabled": r["email_enabled"],
            }
            for r in rows
        ]
    }


def update_preferences(db: Session, user_id: UUID, changes: list[tuple[str, bool]]) -> dict:
    """Turn email on or off for optional notification types. Mandatory types are refused."""
    codes = [code for code, _ in changes]
    known = dict(
        db.execute(
            text("select code, mandatory from gig.notification_types where code = any(:codes)"),
            {"codes": codes},
        ).all()
    )
    unknown = [code for code in codes if code not in known]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown notification type: {unknown[0]}")
    locked = [code for code in codes if known[code]]
    if locked:
        title = MESSAGES.get(locked[0], DEFAULT_MESSAGE)[0]
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f'"{title}" emails are required and cannot be turned off'
        )

    for code, enabled in changes:
        db.execute(
            text(
                """insert into gig.notification_preferences (user_id, type_code, channel, enabled, updated_at)
                   values (:uid, :code, 'email', :enabled, now())
                   on conflict (user_id, type_code, channel)
                   do update set enabled = excluded.enabled, updated_at = now()"""
            ),
            {"uid": user_id, "code": code, "enabled": enabled},
        )
    db.commit()
    return list_preferences(db, user_id)
