"""Notifications: list mine, count the unread ones, mark them as read, pin them, and choose email alerts.

Where a notification comes from, start to finish:
    1. Something happens, e.g. a worker applies to a task.
    2. That feature calls notify() below (or a database function calls gig.notify() directly).
    3. gig.notify() inserts a row into gig.notifications, and a row into
       gig.notification_deliveries if the user wants that type by email.
    4. The bell in the frontend asks GET /notifications/unread-count every 30 seconds.
    5. delivery.py sends the queued emails in the background.

Rows store only a type code (e.g. "proposal_received") and the task id. The text people read is
built from MESSAGES when the notification is listed, so wording can change without touching data.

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
# To add a new kind of notification: add a row to gig.notification_types (a migration) and a line here.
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
    # dedupe: a unique key such as "hired:<job id>". If the same event is reported twice,
    # the database ignores the second one, so the user never gets a duplicate.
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
        # The email was queued by gig.notify(); cancel it because the caller sends its own.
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
    """How many of my notifications have no read_at yet (the number on the bell)."""
    return db.execute(
        text("select count(*) from gig.notifications where user_id = :uid and read_at is null"),
        {"uid": user_id},
    ).scalar_one()

def _pin_count(db: Session, user_id: UUID) -> int:
    """How many of my notifications are pinned. Used to enforce the limit of 3."""
    return db.execute(
        text("select count(*) from gig.notifications where user_id = :uid and is_pinned is True"),
        {"uid": user_id}
    ).scalar_one()


def _notification_out(row) -> dict:
    """Turn one database row into the JSON shape of NotificationOut (schemas.py)."""
    # The readable text is built here from the type code and the task title.
    title, message = render(row["type_code"], row["job_title"])
    return {
        "id": row["id"],
        "type": row["type_code"],
        "category": row["category"],
        "title": title,
        "message": message,
        "job_id": row["job_id"],
        "is_read": row["read_at"] is not None,  # the database stores a time; the frontend only needs yes/no
        "created_at": row["created_at"],
        "is_pinned": row["is_pinned"]
    }


# ---------- read ----------


def list_notifications(db: Session, user_id: UUID, *, unread_only: bool, limit: int, offset: int) -> dict:
    """One page of my notifications: pinned first, then newest first."""
    _act_as(db, user_id)
    # Only ever my own rows. The "Unread" tab adds one more condition.
    where = "n.user_id = :uid" + (" and n.read_at is null" if unread_only else "")

    # Count all matches (ignoring the page) so the frontend knows whether to show "Load more".
    total = db.execute(text(f"select count(*) from gig.notifications n where {where}"), {"uid": user_id}).scalar_one()
    # The page itself. notification_types gives the category (job, money, ...); jobs gives the task
    # title, with a LEFT join because some notifications (e.g. password changed) have no task.
    # Sort: "is_pinned desc" puts true before false, so pinned rows come first; then newest first;
    # n.id breaks ties so paging never repeats or skips a row.
    rows = (
        db.execute(
            text(
                f"""select n.id, n.type_code, nt.category, n.is_pinned, n.job_id, j.title as job_title, n.read_at, n.created_at
                    from gig.notifications n
                    join gig.notification_types nt on nt.code = n.type_code
                    left join gig.jobs j on j.id = n.job_id
                    where {where}
                    order by n.is_pinned desc, n.created_at desc, n.id desc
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
    """The bell's number. Called often (every 30 s per open tab), so it is one small query."""
    _act_as(db, user_id)
    return {"unread_count": _unread_count(db, user_id)}


# ---------- pin ----------


def pin_notification(db: Session, user_id: UUID, notification_id: UUID) -> dict:
    """Toggle the pin on one of my notifications.

    Rules: only the owner can pin (others get 404, so they cannot even tell it exists),
    at most 3 pinned at a time (409), and pinning leaves read_at alone, so read/unread does not change.
    """
    _act_as(db, user_id)
    params = {"id": notification_id, "uid": user_id}
    # Step 1: find the notification, but only among my own ("and user_id = :uid").
    row = db.execute(
        text("select is_pinned from gig.notifications where id = :id and user_id = :uid"), params
    ).first()
    if row is None:  # check this first, so someone else's id is always 404
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found")
    # Step 2: it is a toggle, so the new state is the opposite of the current one.
    pin = not row.is_pinned
    # Step 3: check the limit only when pinning; unpinning must always work.
    if pin and _pin_count(db, user_id) >= 3:  # the limit applies only when pinning
        raise HTTPException(status.HTTP_409_CONFLICT, "You can pin up to 3 notifications")
    # Step 4: save the new state. Only is_pinned changes.
    db.execute(
        text("update gig.notifications set is_pinned = :pin where id = :id and user_id = :uid"),
        {**params, "pin": pin},
    )
    count = _pin_count(db, user_id)
    db.commit()  # nothing is saved until commit
    return {"is_pinned": pin, "pin_count": count}




# ---------- mark as read ----------


def mark_read(db: Session, user_id: UUID, notification_id: UUID) -> dict:
    """Mark one notification as read. Doing it twice is fine."""
    _act_as(db, user_id)
    # "read_at is null" keeps the first read time if it was already read.
    db.execute(
        text("update gig.notifications set read_at = now() where id = :id and user_id = :uid and read_at is null"),
        {"id": notification_id, "uid": user_id},
    )
    # The update above changes 0 rows both when it was already read and when it is not mine,
    # so check separately that the notification exists and belongs to me.
    exists = db.execute(
        text("select 1 from gig.notifications where id = :id and user_id = :uid"),
        {"id": notification_id, "uid": user_id},
    ).first()
    if exists is None:
        db.rollback()  # undo anything from this request before reporting the error
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found")

    count = _unread_count(db, user_id)  # counted before the commit, while the database still knows who I am
    db.commit()
    return {"unread_count": count}


def mark_all_read(db: Session, user_id: UUID) -> dict:
    """The "Mark all as read" button. Returns 0 as the new unread count."""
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
    """Every notification type with whether it is emailed to me.

    Per type: a mandatory type uses its default; otherwise my saved choice, or the default if I
    never changed it (that is what coalesce does: the first value that is not null).
    """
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
    # Look up every requested type at once: code -> is it mandatory?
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

    # "Upsert": insert my choice, or update it if I already have a row for this type.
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

