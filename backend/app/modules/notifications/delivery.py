"""Send the email deliveries that gig.notify() queues in notification_deliveries.

A background loop (started in main.py) claims a small batch of pending rows, emails each one
through Brevo and records the result. SMS has no provider yet, so SMS rows are marked skipped.
Rows are claimed with FOR UPDATE SKIP LOCKED, so several server processes never send twice.
"""

import asyncio
import html
import logging
from datetime import timedelta

from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.integrations.email_client import EmailConfigError, EmailSendError, send_email
from app.modules.notifications.service import render

logger = logging.getLogger("uvicorn.error")

BATCH_SIZE = 20
MAX_ATTEMPTS = 3
POLL_SECONDS = 10
# Never email about old events, e.g. deliveries queued before this sender existed.
MAX_AGE = timedelta(hours=24)


def build_email(type_code: str, job_title: str | None, full_name: str | None) -> tuple[str, str, str]:
    """Return (subject, text, html) for one notification email."""
    # Same title and message as the bell, via render(). Every inserted value goes through
    # html.escape, so a task title cannot inject HTML into the email.
    title, message = render(type_code, job_title)
    link = f"{settings.FRONTEND_URL}/notifications"
    greeting = f"Hi {full_name}," if full_name else "Hi,"
    footer = "You can choose which updates you get by email on your notifications page."
    body = f"{greeting}\n\n{message}\n\nOpen GIG: {link}\n\n{footer}"
    page = (
        '<div style="font-family:Arial,sans-serif;color:#063830;max-width:520px">'
        f"<p>{html.escape(greeting)}</p>"
        f'<p style="font-size:18px;font-weight:bold;margin:16px 0 4px">{html.escape(title)}</p>'
        f"<p>{html.escape(message)}</p>"
        f'<p><a href="{html.escape(link)}" style="display:inline-block;background:#2bad80;color:#032f26;'
        'padding:10px 18px;border-radius:10px;font-weight:bold;text-decoration:none">Open GIG</a></p>'
        f'<p style="color:#526d65;font-size:12px">{html.escape(footer)}</p>'
        "</div>"
    )
    return f"GIG: {title}", body, page


def send_pending(session_factory=SessionLocal) -> int:
    """Handle one batch of pending deliveries. Returns how many rows were handled."""
    with session_factory() as db:
        rows = (
            db.execute(
                text(
                    """select d.id, d.channel, d.attempts, n.type_code, n.created_at,
                              j.title as job_title, u.email, u.full_name,
                              n.created_at < now() - make_interval(secs => :max_age) as too_old
                       from gig.notification_deliveries d
                       join gig.notifications n on n.id = d.notification_id
                       join gig.users u on u.id = n.user_id
                       left join gig.jobs j on j.id = n.job_id
                       where d.status = 'pending'
                       order by n.created_at
                       limit :limit
                       for update of d skip locked"""
                ),
                {"limit": BATCH_SIZE, "max_age": MAX_AGE.total_seconds()},
            )
            .mappings()
            .all()
        )

        # Decide what happens to each delivery: sent, skipped (never retried) or failed/pending (retry).
        for row in rows:
            status, error = "sent", None
            if row["channel"] != "email":
                status, error = "skipped", "No SMS provider is configured"
            elif row["too_old"]:
                status, error = "skipped", "Notification is too old to email"
            elif not row["email"]:
                status, error = "skipped", "User has no email address"
            else:
                try:
                    send_email(row["email"], *build_email(row["type_code"], row["job_title"], row["full_name"]))
                except EmailConfigError:
                    status, error = "skipped", "Email is not configured"
                except EmailSendError as exc:
                    # send_email already logged Brevo's status; keep the row for a retry.
                    attempts = row["attempts"] + 1
                    status = "failed" if attempts >= MAX_ATTEMPTS else "pending"
                    error = str(exc)

            tried = row["channel"] == "email" and status != "skipped"  # a send was attempted
            db.execute(
                text(
                    """update gig.notification_deliveries
                       set status = cast(:status as varchar), last_error = cast(:error as text),
                           attempts = attempts + :tried,
                           sent_at = case when :sent then now() else sent_at end
                       where id = :id"""
                ),
                {"status": status, "error": error, "tried": int(tried), "sent": status == "sent", "id": row["id"]},
            )
        db.commit()
        return len(rows)


async def worker_loop() -> None:
    """Runs forever in the background, started when the server starts (main.py)."""
    while True:
        try:
            # Keep going while full batches come back, then wait.
            while await asyncio.to_thread(send_pending) == BATCH_SIZE:
                pass
        except Exception as exc:
            logger.error("Notification email sender failed: %s", type(exc).__name__)
        await asyncio.sleep(POLL_SECONDS)
