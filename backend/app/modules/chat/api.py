"""HTTP and WebSocket endpoints for the job chat between a client and the worker they hired.

    GET  /chat/jobs/{job_id}                 message history (100 at a time; ?before= for older)
    POST /chat/jobs/{job_id}/ticket          a one-time pass to open the live connection
    WS   /chat/jobs/{job_id}/ws              the live chat connection (WebSocket)
    POST /chat/jobs/{job_id}/report          report the other person (optionally one message)
    GET  /chat/admin/reports/{id}/transcript admins: the whole reported conversation
    POST /chat/admin/reports/{id}/messages/{message_id}/hide   admins: hide one message

How a chat opens (frontend JobChat.tsx does these in order):
    1. GET history, to show the messages straight away.
    2. POST ticket. Browsers cannot send the login token as a header on a WebSocket, so the frontend
       first gets a ticket over normal HTTP (where the token works) and sends it in the WebSocket's
       protocol header instead. A ticket works once and expires after 60 seconds.
    3. Open the WebSocket. The server checks the website's origin and the ticket, then loops:
       every second it sends any new messages, and it saves any message the browser sends.

The conversation itself is created when the client hires the worker (payments/escrow.py).
"""

import asyncio
import json
import time
from collections import deque
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from jose import jwt
from sqlalchemy.orm import Session
from app.core.database import get_db, SessionLocal
from app.modules.auth.dependencies import CurrentUser, bearer_scheme
from app.core.config import settings
from app.modules.admin.dependencies import AdminUser
from . import reports, service

router = APIRouter(prefix='/chat', tags=['Chat'])
# A database session, supplied by get_db for each request.
Database = Annotated[Session, Depends(get_db)]


@router.get('/jobs/{job_id}')
def history(job_id: UUID, user: CurrentUser, db: Database,
            after: Annotated[int, Query(ge=0)] = 0, before: Annotated[int | None, Query(ge=1)] = None):
    """Messages of this job's chat. Only its client and hired worker may read it (else 404)."""
    # Every message has a growing number "seq". after/before pick messages newer/older than a seq.
    return service.history(db, job_id, user.id, after, before)


@router.post('/jobs/{job_id}/report', status_code=201, response_model=reports.ChatReportCreated)
def report(job_id: UUID, data: reports.ChatReportCreate, user: CurrentUser, db: Database):
    """Report the other person in this job's chat (optionally one of their messages) to the admins."""
    return reports.report_chat(db, user.id, job_id, data)


@router.get('/admin/reports/{report_id}/transcript')
def report_transcript(report_id: UUID, _admin: AdminUser, db: Database):
    """Admins: the whole conversation behind a report, hidden messages included."""
    return reports.transcript(db, report_id)


@router.post('/admin/reports/{report_id}/messages/{message_id}/hide')
def hide_message(report_id: UUID, message_id: UUID, data: reports.HideRequest, admin: AdminUser, db: Database):
    """Admins: hide a message from both people. The text is kept as evidence."""
    return reports.hide_message(db, admin.id, report_id, message_id, data.reason)


@router.post('/jobs/{job_id}/ticket')
def ticket(job_id: UUID, user: CurrentUser, db: Database, credentials=Depends(bearer_scheme)):
    """Step 2 of opening a chat: a one-time ticket for the WebSocket (see the top of this file)."""
    # The ticket remembers the login token's issue and expiry times, so the live chat closes
    # when the login expires or the password is changed.
    # CurrentUser already verifies this bearer token, including password-change revocation.
    claims = jwt.get_unverified_claims(credentials.credentials)
    return {'ticket': service.ticket(db, job_id, user.id, int(claims['iat']), int(claims['exp']))}


def database_call(websocket, fn, *args):
    """Run fn(db, *args) with a short-lived database session.

    A WebSocket stays open for minutes, so it must not hold one session the whole time;
    each step opens one, uses it and closes it.
    """
    factory = websocket.app.dependency_overrides.get(get_db)
    # Production always uses a short session; tests may bind the rollback transaction.
    if factory:
        value = factory()
        if isinstance(value, Session):
            return fn(value, *args)
    with SessionLocal() as db:
        return fn(db, *args)


@router.websocket('/jobs/{job_id}/ws')
async def chat(websocket: WebSocket, job_id: UUID):
    """The live chat connection. Messages sent to the browser have a "type":

        history  new messages since the last send (plus hidden ids and whether chat is writable)
        ack      "your message with this id was saved"
        error    a problem with the last message (too long, too fast, chat closed...)
    """
    # Security check 1: only our own website may connect (blocks other sites using a visitor's login).
    allowed = {s.strip() for s in settings.CHAT_ALLOWED_ORIGINS.split(',') if s.strip()}
    if websocket.headers.get('origin') not in allowed:
        await websocket.close(code=1008)
        return
    # Security check 2: the one-time ticket, sent as a protocol named "ticket.<value>".
    protocols = websocket.headers.get('sec-websocket-protocol', '').split(',')
    raw = next((p.strip()[7:] for p in protocols if p.strip().startswith('ticket.')), '')
    try:
        user_id, issued, expires = await asyncio.to_thread(database_call, websocket, service.consume, job_id, raw)
    except HTTPException:
        await websocket.close(code=1008)
        return
    await websocket.accept(subprotocol='chat')
    cursor = 0  # seq of the last message already sent to this browser
    arrivals = deque()  # times of this connection's recent messages, for the rate limit
    try:
        # Main loop, about once per second: send new messages, then wait up to 1 s for one from the browser.
        while True:
            def poll(db):
                # Re-check every time: still a member, login still valid, then fetch what is new.
                _, _, user = service.member(db, job_id, user_id)
                service.check_session(user, issued, expires)
                return service.history(db, job_id, user_id, cursor)
            try:
                state = await asyncio.to_thread(database_call, websocket, poll)
                await websocket.send_json({'type': 'history', **state})
                if state['messages']:
                    cursor = state['messages'][-1]['seq']
                try:
                    raw = await asyncio.wait_for(websocket.receive_text(), timeout=1)
                except asyncio.TimeoutError:
                    continue
                # Limits: a message frame of at most 24,000 characters, and 20 messages per 10 seconds.
                if len(raw) > 24000:
                    await websocket.close(code=1009)
                    return
                stamp = time.monotonic()
                while arrivals and stamp-arrivals[0] > 10:
                    arrivals.popleft()
                if len(arrivals) >= 20:
                    raise HTTPException(429, 'Too many messages; wait a few seconds')
                arrivals.append(stamp)
                # The browser sends {"id": "<uuid it made>", "body": "text"}.
                try:
                    data = json.loads(raw)
                    if not isinstance(data, dict):
                        raise ValueError()
                    message_id = UUID(data['id'])
                    body = data['body']
                except (ValueError, KeyError, TypeError):
                    raise HTTPException(422, 'Invalid message') from None
                # Database work runs in a thread so this server keeps serving other chats meanwhile.
                saved = await asyncio.to_thread(database_call, websocket, service.send, job_id, user_id, message_id, body)
                await websocket.send_json({'type': 'ack', 'id': saved})
            except HTTPException as exc:
                # Lost access (logged out, removed from the task): close. Anything else: tell the browser.
                if exc.status_code in {401, 404}:
                    await websocket.close(code=1008)
                    return
                await websocket.send_json({'type': 'error', 'message': exc.detail})
    except WebSocketDisconnect:
        pass
