"""Explicit approval lifecycle. Payouts/refunds are local sandbox simulations."""
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, text, func

from app.modules.jobs.models import Job, JobStatusHistory
from app.modules.proposals.models import Proposal
from app.modules.users.models import User
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.deliveries.models import JobDelivery
from app.modules.chat.models import Conversation
from app.modules.verification.access import is_identity_verified
from .models import Escrow, Payment, Refund, Receipt, Payout, PayoutAccount
from .service import account, transfer, now
from app.modules.notifications.service import notify


def actor(db, role, user_id):
    # SQLAlchemy versions that autoflush textual SQL must not save a partially
    # assembled lifecycle transition before its actor/status are ready.
    with db.no_autoflush:
        db.execute(text("SELECT set_config('app.actor_role', :role, true), set_config('app.user_id', :user_id, true)"), {'role': role, 'user_id': str(user_id)})


def change_status(db, job, status, role, user_id):
    # Job status and its dependent fields must reach PostgreSQL in one UPDATE.
    # Keep actor setup AND the trigger lookup inside this block: either query
    # could otherwise flush the hired fields while the job is still funded.
    with db.no_autoflush:
        actor(db, role, user_id)
        triggered = db.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='gig.jobs'::regclass AND tgname='jobs_status_log_upd' AND NOT tgisinternal)"))
        if not triggered:
            db.add(JobStatusHistory(job_id=job.id, from_status=job.status, to_status=status, actor_role=role, actor_user_id=user_id))
            job.status_changed_at = now()
            job.version += 1
        job.status = status


def load(db, job_id, user_id, role):
    job = db.scalar(select(Job).where(Job.id == job_id, Job.deleted_at.is_(None)).with_for_update().execution_options(populate_existing=True))
    if job is None or (role == 'worker' and job.moderation_status == 'bad') or (job.client_user_id if role == 'client' else job.hired_worker_user_id) != user_id:
        raise HTTPException(404, 'Job not found')
    e = db.scalar(select(Escrow).where(Escrow.job_id == job.id).with_for_update().execution_options(populate_existing=True))
    if e is None:
        raise HTTPException(409, 'This job has no escrow')
    p = db.scalar(select(Payment).where(Payment.escrow_id == e.id, Payment.status == 'succeeded'))
    if p is None:
        raise HTTPException(409, 'Escrow has not been funded')
    # All money operations take this global account lock first, preventing lock-order races.
    account(db, 'aggregator_clearing')
    return job, e, p


def require(job, e, statuses):
    if job.status not in statuses or e.status != 'held':
        raise HTTPException(409, 'This action is not available in the current job or escrow status')


def simulate_refund(db, p, amount, reason, source, kind):
    if amount <= 0:
        return
    refund = Refund(id=uuid4(), idempotency_key=f'sim:{reason}:{p.id}', client_user_id=p.client_user_id,
                    job_id=p.job_id, escrow_id=p.escrow_id, original_payment_id=p.id,
                    amount_poisha=amount, reason=reason, status='pending')
    payable = account(db, 'client_refund_payable', owner=p.client_user_id)
    # The required originating transaction is created before the refund row.
    origin = transfer(db, p, kind, source, payable, amount)
    refund.ledger_transaction_id = origin
    db.add(refund)
    db.flush()
    sent = transfer(db, p, 'REFUND_SENT', payable, account(db, 'aggregator_clearing'), amount,
                    key=f'sim-refund:{refund.id}', refund_id=refund.id)
    refund.status, refund.settle_txn_id, refund.completed_at = 'succeeded', sent, now()
    refund.aggregator_refund_ref = f'SIMULATED-REFUND-{refund.id}'
    db.add(Receipt(kind='client_refund', user_id=p.client_user_id, job_id=p.job_id,
                   refund_id=refund.id, ledger_transaction_id=sent, gross_poisha=amount, net_poisha=amount))


def hire(db, user_id, job_id, proposal_id):
    job, e, p = load(db, job_id, user_id, 'client')
    if job.hired_proposal_id == proposal_id:
        return job
    require(job, e, {'funded'})
    if job.moderation_status == 'bad':
        raise HTTPException(409, 'This job was rejected by moderation; cancel it to refund the budget')
    if job.hire_by_at <= now():
        raise HTTPException(409, 'The hiring window has closed')
    proposal = db.scalar(select(Proposal).where(Proposal.id == proposal_id, Proposal.job_id == job.id).with_for_update())
    if proposal is None or proposal.status != 'pending':
        raise HTTPException(409, 'Choose a pending application for this job')
    worker = db.get(User, proposal.worker_user_id)
    if worker is None or worker.status != 'active' or worker.deleted_at or not is_identity_verified(worker):
        raise HTTPException(409, 'This worker is not eligible for hiring')
    if proposal.bid_poisha > e.held_poisha:
        raise HTTPException(409, 'The agreed price exceeds escrow funds')
    diff = e.held_poisha - proposal.bid_poisha
    simulate_refund(db, p, diff, 'lower_bid_difference', account(db, 'job_escrow', job=job.id), 'PARTIAL_REFUND')
    e.agreed_price_poisha, e.held_poisha = proposal.bid_poisha, proposal.bid_poisha
    e.refunded_poisha += diff
    actor(db, 'client', user_id)
    proposal.status, proposal.accepted_at = 'accepted', now()
    # Flush acceptance under the client actor before closing the other proposals.
    db.flush()
    actor(db, 'system', '')
    for other in db.scalars(select(Proposal).where(Proposal.job_id == job.id, Proposal.status == 'pending').with_for_update()):
        other.status, other.rejection_reason, other.rejected_at = 'rejected', 'another_worker_hired', now()
    db.flush()
    job.hired_proposal_id, job.hired_worker_user_id, job.hired_proposal_status = proposal.id, proposal.worker_user_id, 'accepted'
    job.hired_at = now()
    job.start_by_at = job.hired_at + timedelta(days=2)
    change_status(db, job, 'assigned', 'client', user_id)
    db.flush()
    if db.scalar(select(Conversation).where(Conversation.job_id == job.id)) is None:
        db.add(Conversation(job_id=job.id, client_user_id=user_id, worker_user_id=proposal.worker_user_id))
    db.commit()
    return job


def start(db, user_id, job_id):
    job, e, _ = load(db, job_id, user_id, 'worker')
    if job.status == 'in_progress':
        return job
    require(job, e, {'assigned'})
    if job.start_by_at and job.start_by_at <= now():
        raise HTTPException(409, 'The start deadline has passed')
    proposal = db.get(Proposal, job.hired_proposal_id)
    seconds = proposal.delivery_value * {'hours': 3600, 'days': 86400, 'weeks': 604800, 'months': 2592000}[proposal.delivery_unit]
    job.started_at, job.due_window_seconds = now(), seconds
    job.due_at = job.started_at + timedelta(seconds=seconds)
    change_status(db, job, 'in_progress', 'worker', user_id)
    notify(db, job.client_user_id, 'marked_in_progress', job_id=job.id, entity_type='job', entity_id=job.id,
           dedupe=f'marked_in_progress:{job.id}')
    db.commit()
    return job


def complete(db, user_id, job_id, note):
    job, e, _ = load(db, job_id, user_id, 'worker')
    if job.status == 'completed':
        return job
    require(job, e, {'in_progress'})
    version = db.scalar(select(func.coalesce(func.max(JobDelivery.version_no), 0)).where(JobDelivery.job_id == job.id)) + 1
    db.add(JobDelivery(job_id=job.id, worker_user_id=user_id, version_no=version, note=note))
    job.completed_at, job.auto_release_at = now(), None
    change_status(db, job, 'completed', 'worker', user_id)
    notify(db, job.client_user_id, 'delivery_submitted', job_id=job.id, entity_type='job', entity_id=job.id,
           dedupe=f'delivery_submitted:{job.id}:{version}')
    db.commit()
    return job


def approve(db, user_id, job_id):
    job, e, p = load(db, job_id, user_id, 'client')
    if job.status == 'payment_released' and e.status == 'released':
        return job
    require(job, e, {'completed'})
    if e.agreed_price_poisha is None or e.held_poisha != e.agreed_price_poisha:
        raise HTTPException(409, 'Escrow does not match the agreed price')
    delivery = db.scalar(select(JobDelivery).where(JobDelivery.job_id == job.id, JobDelivery.response == 'pending').with_for_update())
    if delivery is None:
        raise HTTPException(409, 'No submitted work awaits approval')
    commission = (e.agreed_price_poisha * e.commission_rate_bps + 5000) // 10000
    net = e.agreed_price_poisha - commission
    source = account(db, 'job_escrow', job=job.id)
    if commission:
        transfer(db, p, 'COMMISSION', source, account(db, 'platform_revenue'), commission)
    tx = None
    if net:
        tx = transfer(db, p, 'WORKER_RELEASE', source, account(db, 'worker_pending', owner=job.hired_worker_user_id), net)
    e.status, e.commission_poisha, e.released_to_worker_poisha, e.held_poisha = 'released', commission, net, 0
    e.settled_at = now()
    # Sandbox earnings are immediately available, while still recording the clearing transfer.
    e.earnings_available_at = now()
    if net:
        transfer(db, p, 'EARNINGS_CLEARED', account(db, 'worker_pending', owner=job.hired_worker_user_id), account(db, 'worker_payable', owner=job.hired_worker_user_id), net)
    e.earnings_cleared_at = now()
    delivery.response, delivery.responded_at, delivery.responded_by = 'approved', now(), user_id
    job.auto_release_at = None
    change_status(db, job, 'payment_released', 'client', user_id)
    worker = db.get(GigWorkerProfile, job.hired_worker_user_id)
    client = db.get(ClientProfile, user_id)
    # Atomic SQL increments avoid lost updates when multiple jobs finish together.
    db.execute(text('UPDATE gig.gig_worker_profiles SET completed_jobs_count = completed_jobs_count + 1 WHERE user_id = :id'), {'id': worker.user_id})
    db.execute(text('UPDATE gig.client_profiles SET jobs_paid_count = jobs_paid_count + 1 WHERE user_id = :id'), {'id': client.user_id})
    db.add(Receipt(kind='worker_release', user_id=job.hired_worker_user_id, job_id=job.id,
                   ledger_transaction_id=tx, gross_poisha=e.agreed_price_poisha, commission_poisha=commission,
                   net_poisha=net, commission_rate_bps=e.commission_rate_bps))
    notify(db, job.hired_worker_user_id, 'payment_released', job_id=job.id, entity_type='job', entity_id=job.id,
           dedupe=f'payment_released:{job.id}')
    db.commit()
    return job


def cancel(db, user_id, job_id):
    job, e, p = load(db, job_id, user_id, 'client')
    if job.status == 'cancelled' and e.status == 'refunded':
        return job
    require(job, e, {'funded', 'assigned'})
    simulate_refund(db, p, e.held_poisha, 'client_cancelled', account(db, 'job_escrow', job=job.id), 'FULL_REFUND')
    e.refunded_poisha += e.held_poisha
    e.held_poisha, e.status, e.settled_at = 0, 'refunded', now()
    actor(db, 'system', '')
    for proposal in db.scalars(select(Proposal).where(Proposal.job_id == job.id, Proposal.status == 'pending').with_for_update()):
        proposal.status, proposal.rejection_reason, proposal.rejected_at = 'rejected', 'job_closed', now()
    db.flush()
    job.cancellation_reason, job.auto_release_at = 'client_cancelled', None
    change_status(db, job, 'cancelled', 'client', user_id)
    notify(db, job.client_user_id, 'refund_sent', job_id=job.id, entity_type='job', entity_id=job.id,
           dedupe=f'refund_sent:{job.id}')
    if job.hired_worker_user_id:
        notify(db, job.hired_worker_user_id, 'job_cancelled', job_id=job.id, entity_type='job', entity_id=job.id,
               dedupe=f'job_cancelled:{job.id}')
    db.commit()
    return job


def payout(db, user_id, job_id):
    job, e, p = load(db, job_id, user_id, 'worker')
    existing = db.scalar(select(Payout).where(Payout.idempotency_key == f'sim-payout:{e.id}'))
    if existing:
        return existing
    if job.status != 'payment_released' or e.status != 'released' or not e.earnings_cleared_at or e.released_to_worker_poisha <= 0:
        raise HTTPException(409, 'No released earnings are available for withdrawal')
    # A fictional destination for sandbox demonstrations; no banking data is collected.
    destination = PayoutAccount(worker_user_id=user_id, destination_type='bkash', destination_encrypted=b'SIMULATED-NO-REAL-ACCOUNT',
                                destination_masked='SANDBOX ONLY', account_holder_name='Sandbox worker', usable_after=now())
    db.add(destination)
    db.flush()
    available = account(db, 'worker_payable', owner=user_id)
    amount = e.released_to_worker_poisha
    if available.balance_poisha < amount:
        raise HTTPException(409, 'Insufficient worker earnings')
    reserved = account(db, 'payout_in_transit', owner=user_id)
    reserve_tx = transfer(db, p, 'PAYOUT_RESERVE', available, reserved, amount)
    result = Payout(id=uuid4(), idempotency_key=f'sim-payout:{e.id}', worker_user_id=user_id, payout_account_id=destination.id,
                    destination_type=destination.destination_type, destination_masked=destination.destination_masked,
                    amount_poisha=amount, reserve_txn_id=reserve_tx, status='requested')
    db.add(result)
    db.flush()
    sent = transfer(db, p, 'PAYOUT_SENT', reserved, account(db, 'aggregator_clearing'), amount, payout_id=result.id)
    result.status, result.settle_txn_id = 'succeeded', sent
    result.sent_at, result.completed_at = now(), now()
    result.aggregator_payout_ref = f'SIMULATED-PAYOUT-{result.id}'
    notify(db, user_id, 'payout_sent', job_id=job.id, entity_type='payout', entity_id=result.id,
           dedupe=f'payout_sent:{result.id}')
    db.commit()
    return result


def workspace(db, user_id, job_id):
    job = db.get(Job, job_id)
    if job is None or job.deleted_at or user_id not in {job.client_user_id, job.hired_worker_user_id} or (user_id != job.client_user_id and job.moderation_status == 'bad'):
        raise HTTPException(404, 'Job not found')
    is_client = user_id == job.client_user_id
    e = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    proposals = []
    if is_client:
        proposals = [{'id': pr.id, 'worker_name': name, 'bid_poisha': pr.bid_poisha, 'status': pr.status, 'cover_letter': pr.cover_letter}
                     for pr, name in db.execute(select(Proposal, User.full_name).join(User, User.id == Proposal.worker_user_id).where(Proposal.job_id == job.id).order_by(Proposal.created_at))]
    delivery = db.scalar(select(JobDelivery).where(JobDelivery.job_id == job.id).order_by(JobDelivery.version_no.desc()))
    refunds = db.scalars(select(Refund).where(Refund.job_id == job.id).order_by(Refund.created_at))
    withdrawal = db.scalar(select(Payout).where(Payout.idempotency_key == f'sim-payout:{e.id}')) if e else None
    return {'chat_available': db.scalar(select(Conversation.id).where(Conversation.job_id == job.id)) is not None, 'simulation': True, 'job_id': job.id, 'title': job.title, 'job_status': job.status,
            'role': 'client' if is_client else 'worker', 'proposals': proposals,
            'escrow_status': e.status if e else None, 'held_poisha': e.held_poisha if e else 0,
            'agreed_price_poisha': e.agreed_price_poisha if e else None,
            'commission_poisha': e.commission_poisha if e else 0,
            'worker_earnings_poisha': e.released_to_worker_poisha if e else 0,
            'delivery_note': delivery.note if delivery else None,
            'payout_status': withdrawal.status if withdrawal else None,
            'refunds': [{'id': r.id, 'amount_poisha': r.amount_poisha, 'status': r.status, 'reason': r.reason,
                         'simulated': bool(r.aggregator_refund_ref and r.aggregator_refund_ref.startswith('SIMULATED-'))} for r in refunds]}


def settle_pending_refund(db, user_id, job_id, refund_id):
    job, e, p = load(db, job_id, user_id, 'client')
    refund = db.scalar(select(Refund).where(Refund.id == refund_id, Refund.job_id == job.id,
                       Refund.client_user_id == user_id).with_for_update().execution_options(populate_existing=True))
    if refund is None:
        raise HTTPException(404, 'Refund not found')
    if refund.status == 'succeeded':
        return refund
    if refund.status not in {'pending', 'manual_review', 'failed_retryable'} or refund.original_payment_id != p.id:
        raise HTTPException(409, 'This refund cannot be simulated')
    source = account(db, 'client_refund_payable', owner=user_id)
    if source.balance_poisha < refund.amount_poisha:
        raise HTTPException(409, 'Refund liability does not match available funds')
    tx = transfer(db, p, 'REFUND_SENT', source, account(db, 'aggregator_clearing'), refund.amount_poisha,
                  key=f'sim-refund:{refund.id}', refund_id=refund.id)
    refund.status, refund.settle_txn_id, refund.completed_at = 'succeeded', tx, now()
    refund.aggregator_refund_ref = f'SIMULATED-REFUND-{refund.id}'
    db.add(Receipt(kind='client_refund', user_id=user_id, job_id=job.id, refund_id=refund.id,
                   ledger_transaction_id=tx, gross_poisha=refund.amount_poisha, net_poisha=refund.amount_poisha))
    db.commit()
    return refund
