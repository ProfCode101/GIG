"""Reporting a job chat, and the admin's view of a reported chat.

A member reports the other person in their job conversation, optionally pointing at one of that
person's messages. The report joins the normal member reports queue (gig.user_reports, source 'chat').
Admins can read the whole conversation as evidence and hide a message, which then shows as
"[Message hidden]" to both people. Messages themselves are never edited or deleted.
"""

import json
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.notifications.service import notify

from .models import Message, MessageHide
from .service import member

ReportReason = Literal["harassment", "scam", "fake_profile", "inappropriate_content", "other"]


class ChatReportCreate(BaseModel):
    """The report form's body. Field() limits give 422 for too short or too long details."""

    reason: ReportReason
    details: str = Field(min_length=10, max_length=2000)
    message_id: UUID | None = None  # one of the other person's messages, or none for the whole chat


class ChatReportCreated(BaseModel):
    id: UUID
    status: str
    created_at: str


class HideRequest(BaseModel):
    """The admin's reason for hiding a message."""

    reason: str = Field(min_length=3, max_length=500)


# ---------- members ----------


def report_chat(db: Session, user_id: UUID, job_id: UUID, data: ChatReportCreate) -> dict:
    """Report the other person in this job's conversation to the admins."""
    _job, room, _user = member(db, job_id, user_id)  # 404 unless I am the client or the hired worker
    # The person being reported is always the other member of the chat.
    other = room.worker_user_id if user_id == room.client_user_id else room.client_user_id

    # If a message is named, it must be in this chat and written by the other person.
    if data.message_id is not None:
        message = db.get(Message, data.message_id)
        if message is None or message.conversation_id != room.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found in this conversation")
        if message.sender_user_id != other:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can only report the other person's messages")

    try:
        row = db.execute(
            text("""insert into gig.user_reports
                        (reporter_user_id, reported_user_id, job_id, reason, details, source, message_id)
                    values (:me, :other, :job, :reason, :details, 'chat', :message)
                    returning id, status, created_at"""),
            {"me": user_id, "other": other, "job": job_id, "reason": data.reason,
             "details": data.details.strip(), "message": data.message_id},
        ).mappings().one()
        # Confirm to the reporter with a notification; saved in the same transaction as the report.
        notify(db, user_id, "report_received", job_id=job_id, entity_type="user_report", entity_id=row["id"],
               dedupe=f"user_report:{row['id']}")
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":  # one open report per person per member
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "You already have an open report about this person. An admin is looking into it",
            ) from exc
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please describe what happened") from exc
    return {"id": row["id"], "status": row["status"], "created_at": row["created_at"].isoformat()}


# ---------- admins ----------


def _chat_report(db: Session, report_id: UUID):
    """Load a report that has a task (and so a conversation), or raise 404."""
    row = db.execute(
        text("""select r.id, r.job_id, r.message_id, r.reporter_user_id, r.reported_user_id, r.status
                from gig.user_reports r where r.id = :id"""),
        {"id": report_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found")
    if row["job_id"] is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This report has no task conversation")
    return row


def transcript(db: Session, report_id: UUID) -> dict:
    """The whole conversation behind a report, as the admin sees it: hidden messages included."""
    report = _chat_report(db, report_id)
    room = db.execute(
        text("""select c.id, c.client_user_id, c.worker_user_id, j.title,
                       cu.full_name as client_name, wu.full_name as worker_name
                from gig.conversations c
                join gig.jobs j on j.id = c.job_id
                join gig.users cu on cu.id = c.client_user_id
                join gig.users wu on wu.id = c.worker_user_id
                where c.job_id = :job"""),
        {"job": report["job_id"]},
    ).mappings().first()
    if room is None:
        return {"report_id": report_id, "job_title": None, "reported_message_id": report["message_id"], "messages": []}

    names = {room["client_user_id"]: f"{room['client_name']} (client)",
             room["worker_user_id"]: f"{room['worker_name']} (worker)"}
    rows = db.execute(
        text("""select m.id, m.seq, m.kind, m.sender_user_id, m.body, m.system_event, m.created_at,
                       h.reason as hidden_reason, h.hidden_at
                from gig.messages m left join gig.message_hides h on h.message_id = m.id
                where m.conversation_id = :room order by m.seq
                limit 500"""),
        {"room": room["id"]},
    ).mappings().all()
    return {
        "report_id": report_id,
        "job_title": room["title"],
        "reported_message_id": report["message_id"],
        "messages": [
            {
                "id": m["id"],
                "sender_name": names.get(m["sender_user_id"], "System"),
                "is_reported_member": m["sender_user_id"] == report["reported_user_id"],
                "body": m["body"] if m["kind"] == "text" else f"[{m['system_event'] or m['kind']}]",
                "created_at": m["created_at"],
                "hidden": m["hidden_at"] is not None,
                "hidden_reason": m["hidden_reason"],
            }
            for m in rows
        ],
    }


def hide_message(db: Session, admin_id: UUID, report_id: UUID, message_id: UUID, reason: str) -> dict:
    """Hide one message of the reported conversation from both people. The text is kept as evidence."""
    report = _chat_report(db, report_id)
    # Conflict of interest: an admin who is part of the dispute may not moderate it.
    if admin_id in (report["reporter_user_id"], report["reported_user_id"]):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't moderate a conversation you are part of")
    message = db.get(Message, message_id)
    if message is None or message.job_id != report["job_id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found in this conversation")
    if message.kind != "text":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only text messages can be hidden")

    # Hiding twice does nothing. Each hide is written to the audit log with the report and reason.
    if db.scalar(select(MessageHide.message_id).where(MessageHide.message_id == message_id)) is None:
        db.execute(text("select set_config('app.user_id', :uid, true), set_config('app.actor_role', 'admin', true)"),
                   {"uid": str(admin_id)})
        db.add(MessageHide(message_id=message_id, hidden_by=admin_id, reason=reason.strip()))
        db.flush()
        db.execute(
            text("select gig.audit('chat_message.hidden', 'message', cast(:id as uuid), cast(:meta as jsonb))"),
            {"id": str(message_id), "meta": json.dumps({"report_id": str(report_id), "reason": reason.strip()})},
        )
        db.commit()
    return transcript(db, report_id)
