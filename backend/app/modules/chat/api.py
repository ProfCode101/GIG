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
Database = Annotated[Session, Depends(get_db)]


@router.get('/jobs/{job_id}')
def history(job_id: UUID, user: CurrentUser, db: Database,
            after: Annotated[int, Query(ge=0)] = 0, before: Annotated[int | None, Query(ge=1)] = None):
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
    # CurrentUser already verifies this bearer token, including password-change revocation.
    claims = jwt.get_unverified_claims(credentials.credentials)
    return {'ticket': service.ticket(db, job_id, user.id, int(claims['iat']), int(claims['exp']))}


def database_call(websocket, fn, *args):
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
    allowed = {s.strip() for s in settings.CHAT_ALLOWED_ORIGINS.split(',') if s.strip()}
    if websocket.headers.get('origin') not in allowed:
        await websocket.close(code=1008)
        return
    protocols = websocket.headers.get('sec-websocket-protocol', '').split(',')
    raw = next((p.strip()[7:] for p in protocols if p.strip().startswith('ticket.')), '')
    try:
        user_id, issued, expires = await asyncio.to_thread(database_call, websocket, service.consume, job_id, raw)
    except HTTPException:
        await websocket.close(code=1008)
        return
    await websocket.accept(subprotocol='chat')
    cursor = 0
    arrivals = deque()
    try:
        while True:
            def poll(db):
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
                if len(raw) > 24000:
                    await websocket.close(code=1009)
                    return
                stamp = time.monotonic()
                while arrivals and stamp-arrivals[0] > 10:
                    arrivals.popleft()
                if len(arrivals) >= 20:
                    raise HTTPException(429, 'Too many messages; wait a few seconds')
                arrivals.append(stamp)
                try:
                    data = json.loads(raw)
                    if not isinstance(data, dict):
                        raise ValueError()
                    message_id = UUID(data['id'])
                    body = data['body']
                except (ValueError, KeyError, TypeError):
                    raise HTTPException(422, 'Invalid message') from None
                saved = await asyncio.to_thread(database_call, websocket, service.send, job_id, user_id, message_id, body)
                await websocket.send_json({'type': 'ack', 'id': saved})
            except HTTPException as exc:
                if exc.status_code in {401, 404}:
                    await websocket.close(code=1008)
                    return
                await websocket.send_json({'type': 'error', 'message': exc.detail})
    except WebSocketDisconnect:
        pass
