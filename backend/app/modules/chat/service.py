"""The chat logic: who may chat, reading history, tickets, and saving messages.

Rules:
    - Only the task's client and its hired worker are in the conversation (member()).
    - Messages can be sent only while the task is assigned or in progress (writable()); afterwards
      the chat is read-only history.
    - Messages are never edited or deleted (a database trigger forbids it). Admins can only hide one.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import select, delete
from app.modules.jobs.models import Job
from app.modules.users.models import User
from .models import Conversation, Message, MessageHide, ChatTicket


def now():
    return datetime.now(timezone.utc)


def member(db, job_id, user_id, lock=False):
    """Return (job, conversation, user) if the user may use this chat; otherwise raise 401 or 404.

    404 (not 403) for non-members, so outsiders cannot even learn that the chat exists.
    lock=True locks the task row while a message is saved, so its status cannot change meanwhile.
    """
    query = select(Job).where(Job.id == job_id)
    if lock:
        query = query.with_for_update()
    job = db.scalar(query.execution_options(populate_existing=True))
    user = db.get(User, user_id)
    if user is None or user.status != 'active' or user.deleted_at:
        raise HTTPException(401, 'Session unavailable')
    room = db.scalar(select(Conversation).where(Conversation.job_id == job_id))
    if (job is None or job.deleted_at or room is None or user_id not in {room.client_user_id, room.worker_user_id}
            or room.client_user_id != job.client_user_id or room.worker_user_id != job.hired_worker_user_id):
        raise HTTPException(404, 'Conversation not found')
    return job, room, user


def writable(job):
    """Can new messages be sent? Only while the work is going on."""
    return job.status in {'assigned', 'in_progress'} and job.completed_at is None


def history(db, job_id, user_id, after=0, before=None):
    """Up to 100 messages, oldest first, plus the chat's state.

    after > 0   the live loop asking "anything newer than seq N?"
    before      the "Load older messages" button
    neither     the newest 100, when the chat opens
    """
    job, room, _ = member(db, job_id, user_id)
    query = select(Message).where(Message.conversation_id == room.id, Message.seq > after)
    if before is not None:
        query = query.where(Message.seq < before)
    # Poll forward with after; initial page and older history read from the newest end.
    forward = after > 0
    rows = list(db.scalars(query.order_by(Message.seq.asc() if forward else Message.seq.desc()).limit(100)))
    if not forward:
        rows.reverse()
    # Every hidden message in this conversation, so open chats can also blank messages already on screen.
    hidden = set(db.scalars(select(MessageHide.message_id).join(Message, Message.id == MessageHide.message_id)
                            .where(Message.conversation_id == room.id)))
    return {'conversation_id': str(room.id), 'user_id': str(user_id), 'title': job.title, 'writable': writable(job),
            'hidden_ids': [str(message_id) for message_id in hidden],
            'messages': [{'id': str(m.id), 'seq': m.seq, 'sender_id': str(m.sender_user_id) if m.sender_user_id else None,
                          'body': '[Message hidden]' if m.id in hidden else m.body if m.kind == 'text' else '[System event]' if m.kind == 'system' else '[Attachment]',
                          'created_at': m.created_at.isoformat()} for m in rows]}


def ticket(db, job_id, user_id, issued_at, auth_expires_at):
    """Make a random one-time ticket. Only its SHA-256 hash is stored, like a password."""
    member(db, job_id, user_id)
    raw = secrets.token_urlsafe(32)
    db.execute(delete(ChatTicket).where(ChatTicket.expires_at < now()))
    db.add(ChatTicket(token_hash=hashlib.sha256(raw.encode()).hexdigest(), job_id=job_id, user_id=user_id,
                      issued_at=issued_at, auth_expires_at=auth_expires_at,
                      expires_at=min(now()+timedelta(seconds=60), datetime.fromtimestamp(auth_expires_at, timezone.utc))))
    db.commit()
    return raw


def consume(db, job_id, raw):
    """Use up a ticket: delete it and return (user_id, issued_at, expires_at) if it was valid.

    Deleting first means a ticket works exactly once, even if two connections race to use it.
    """
    if not raw or len(raw) > 100:
        raise HTTPException(401, 'Invalid ticket')
    row = db.execute(delete(ChatTicket).where(ChatTicket.token_hash == hashlib.sha256(raw.encode()).hexdigest(),
        ChatTicket.job_id == job_id).returning(ChatTicket)).scalar_one_or_none()
    values = (row.user_id, row.issued_at, row.auth_expires_at, row.expires_at) if row else None
    db.commit()  # Consume once even if membership or account state changed.
    if values is None or values[3] <= now() or values[2] <= int(now().timestamp()):
        raise HTTPException(401, 'Ticket expired or already used')
    job, room, user = member(db, job_id, values[0])
    check_session(user, values[1], values[2])
    return values[:3]


def check_session(user, issued_at, expires_at):
    """401 if the login has expired, or the password was changed after this login."""
    if expires_at <= int(now().timestamp()) or (user.password_updated_at and issued_at < int(user.password_updated_at.timestamp())):
        raise HTTPException(401, 'Session expired')


def send(db, job_id, user_id, message_id, body):
    """Save one message and return its id.

    The browser makes the message id. If the connection drops and the browser sends the same
    message again, the second copy is recognised by its id and not saved twice.
    """
    job, room, _ = member(db, job_id, user_id, lock=True)
    # Already saved (a retry)? Then just confirm it again.
    prior = db.get(Message, message_id)
    if prior:
        if prior.conversation_id != room.id or prior.sender_user_id != user_id or prior.body != body:
            raise HTTPException(409, 'Message ID is already used')
        return str(prior.id)
    if not writable(job):
        raise HTTPException(409, 'Chat is read-only after work is completed or closed')
    if not isinstance(body, str) or not body.strip() or len(body) > 5000:
        raise HTTPException(422, 'Message must contain 1–5000 characters')
    # Existing database triggers can use this actor; sender is never supplied by the client.
    from sqlalchemy import text
    db.execute(text("SELECT set_config('app.user_id', :uid, true), set_config('app.actor_role', :role, true)"),
               {'uid': str(user_id), 'role': 'client' if user_id == room.client_user_id else 'worker'})
    db.add(Message(id=message_id, conversation_id=room.id, job_id=job.id, kind='text', sender_user_id=user_id, body=body))
    db.commit()
    return str(message_id)
