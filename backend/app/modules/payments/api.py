from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.modules.auth.dependencies import CurrentUser
from app.modules.jobs.models import Job
from .models import Payment
from app.modules.platform.models import PlatformSetting
from . import service, escrow
from pydantic import BaseModel, Field

router = APIRouter(prefix='/payments', tags=['Payments'])
Database = Annotated[Session, Depends(get_db)]


@router.post('/jobs/{job_id}/checkout')
def checkout(job_id: UUID, request: Request, user: CurrentUser, db: Database):
    return service.checkout(db, user, job_id, request.client.host if request.client else "127.0.0.1")


@router.get('/jobs/{job_id}')
def funding(job_id: UUID, user: CurrentUser, db: Database):
    job = db.get(Job, job_id)
    if job is None or job.client_user_id != user.id:
        raise HTTPException(404, 'Task not found')
    p = db.scalar(select(Payment).where(Payment.job_id == job_id).order_by(Payment.created_at.desc()))
    bps = db.scalar(select(PlatformSetting.value_int).where(PlatformSetting.key == 'gateway_charge_bps')) or 0
    total = job.budget_poisha + (job.budget_poisha * bps + 5000) // 10000
    return {'checkout_available': p is None or p.status in ('failed', 'cancelled'), 'job_id': job.id, 'title': job.title, 'job_status': job.status, 'budget_poisha': job.budget_poisha, 'payment_id': p.id if p else None, 'payment_status': p.status if p else None, 'amount_poisha': p.amount_poisha if p else total}


@router.get('/return')
@router.post('/return')
async def payment_return(request: Request, db: Database):
    data = dict(request.query_params) if request.method == 'GET' else dict(await request.form())
    # The returned order ID only locates a payment; verification controls funding.
    p = service.process(db, data)
    return RedirectResponse(f'{settings.PAYMENT_FRONTEND_URL}/payments/jobs/{p.job_id}', status_code=303)


@router.post('/jobs/{job_id}/reconcile')
def reconcile(job_id: UUID, user: CurrentUser, db: Database):
    funding(job_id, user, db)
    p = db.scalar(select(Payment).where(Payment.job_id == job_id).order_by(Payment.created_at.desc()))
    if p and p.status == 'pending':
        service.process(db, {'order_id': p.aggregator_session_id})
    return funding(job_id, user, db)


@router.get('/mine')
def my_funding_jobs(user: CurrentUser, db: Database):
    jobs = db.scalars(select(Job).where(Job.client_user_id == user.id, Job.deleted_at.is_(None)).order_by(Job.created_at.desc()).limit(100))
    return [{'id': j.id, 'title': j.title, 'status': j.status, 'moderation_status': j.moderation_status, 'moderation_state': j.moderation_state, 'moderation_reason': j.moderation_reason, 'moderation_configured': bool(settings.GEMINI_API_KEY)} for j in jobs]


# Lifecycle operations use the same authenticated actor and lock the job before money moves.
class HireRequest(BaseModel):
    proposal_id: UUID


class DeliveryRequest(BaseModel):
    note: str = Field(min_length=1, max_length=5000)


@router.get('/jobs/{job_id}/escrow')
def escrow_workspace(job_id: UUID, user: CurrentUser, db: Database):
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/hire')
def hire_worker(job_id: UUID, data: HireRequest, user: CurrentUser, db: Database):
    escrow.hire(db, user.id, job_id, data.proposal_id)
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/start')
def start_work(job_id: UUID, user: CurrentUser, db: Database):
    escrow.start(db, user.id, job_id)
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/complete')
def complete_work(job_id: UUID, data: DeliveryRequest, user: CurrentUser, db: Database):
    if not data.note.strip():
        raise HTTPException(422, 'Describe the work you completed')
    escrow.complete(db, user.id, job_id, data.note.strip())
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/approve')
def approve_work(job_id: UUID, user: CurrentUser, db: Database):
    escrow.approve(db, user.id, job_id)
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/cancel-refund')
def cancel_and_refund(job_id: UUID, user: CurrentUser, db: Database):
    escrow.cancel(db, user.id, job_id)
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/simulate-payout')
def simulated_payout(job_id: UUID, user: CurrentUser, db: Database):
    escrow.payout(db, user.id, job_id)
    return escrow.workspace(db, user.id, job_id)


@router.get('/worker-jobs')
def worker_escrow_jobs(user: CurrentUser, db: Database):
    jobs = db.scalars(select(Job).where(Job.hired_worker_user_id == user.id, Job.deleted_at.is_(None), Job.moderation_status.is_distinct_from('bad')).order_by(Job.created_at.desc()).limit(100))
    return [{'id': j.id, 'title': j.title, 'status': j.status} for j in jobs]


@router.post('/jobs/{job_id}/refunds/{refund_id}/simulate')
def simulated_refund(job_id: UUID, refund_id: UUID, user: CurrentUser, db: Database):
    escrow.settle_pending_refund(db, user.id, job_id, refund_id)
    return escrow.workspace(db, user.id, job_id)


@router.post('/jobs/{job_id}/retry-moderation')
def retry_moderation(job_id: UUID, user: CurrentUser, db: Database):
    job = db.scalar(select(Job).where(Job.id == job_id, Job.client_user_id == user.id).with_for_update())
    if job is None:
        raise HTTPException(404, 'Job not found')
    if not settings.GEMINI_API_KEY:
        raise HTTPException(503, 'Gemini moderation is not configured')
    if job.moderation_state != 'failed' or job.moderation_status is not None:
        raise HTTPException(409, 'Only failed reviews without a verdict can be retried')
    job.moderation_state, job.moderation_attempts, job.moderation_error = 'pending', 0, None
    db.commit()
    return {'queued': True}
