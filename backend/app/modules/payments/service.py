from datetime import datetime, timedelta, timezone
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from app.integrations import payment as gateway
from app.modules.notifications.service import notify
from app.modules.jobs.models import Job
from app.modules.platform.models import PlatformSetting
from .models import Payment, PaymentEvent, Escrow, LedgerAccount, LedgerEntry, LedgerTransaction, Receipt, Refund


def now():
    return datetime.now(timezone.utc)


def account(db, kind, owner=None, job=None):
    # Serialize account creation and postings across concurrent jobs for one client.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {'key': f'payment:{kind}:{owner}:{job}'})
    row = db.scalar(select(LedgerAccount).where(LedgerAccount.type == kind, LedgerAccount.owner_user_id == owner, LedgerAccount.job_id == job).with_for_update().execution_options(populate_existing=True))
    if row is None:
        row = LedgerAccount(type=kind, owner_user_id=owner, job_id=job, allow_negative=kind == 'aggregator_clearing')
        db.add(row)
        db.flush()
    return row


def transfer(db, p, kind, source, destination, amount, *, key=None, refund_id=None, payout_id=None):
    tx = LedgerTransaction(id=uuid4(), type=kind, idempotency_key=key or f'{kind}:{p.id}', job_id=p.job_id, escrow_id=p.escrow_id, payment_id=p.id, refund_id=refund_id, payout_id=payout_id, actor='system')
    db.add(tx)
    db.flush()
    db.add_all([LedgerEntry(transaction_id=tx.id, account_id=source.id, amount_poisha=-amount), LedgerEntry(transaction_id=tx.id, account_id=destination.id, amount_poisha=amount)])
    # Full SQL installations maintain balances through this trigger; Alembic tables do not.
    triggered = db.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='gig.ledger_entries'::regclass AND tgname='ledger_apply_entry' AND NOT tgisinternal)"))
    if not triggered:
        source.balance_poisha -= amount
        destination.balance_poisha += amount
    db.flush()
    db.refresh(source)
    db.refresh(destination)
    return tx.id


def checkout(db, user, job_id, client_ip="127.0.0.1"):
    job = db.scalar(select(Job).where(Job.id == job_id, Job.deleted_at.is_(None)).with_for_update())
    if job is None or job.client_user_id != user.id:
        raise HTTPException(404, 'Task not found')
    if job.status != 'posted' or job.unpaid_expires_at <= now() or job.deadline_at <= now():
        raise HTTPException(409, 'This task cannot be funded')
    pending = db.scalar(select(Payment).where(Payment.job_id == job.id, Payment.status == 'pending'))
    if pending:
        session = db.scalar(select(PaymentEvent).where(PaymentEvent.aggregator_event_id == f'checkout:{pending.id}'))
        if session and gateway.checkout_url_valid(session.payload.get('checkout_url')) and pending.expires_at > now():
            return {'payment_id': pending.id, 'checkout_url': session.payload['checkout_url']}
        # Never create a second charge while the first payment can still settle.
        raise HTTPException(409, 'A payment is awaiting confirmation. Check its status before starting another checkout.')
    auth = gateway.authenticate()
    values = dict(db.execute(select(PlatformSetting.key, PlatformSetting.value_int)).tuples().all())
    escrow = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    if escrow is None:
        escrow = Escrow(job_id=job.id, client_user_id=user.id, ledger_account_id=account(db, 'job_escrow', job=job.id).id, budget_poisha=job.budget_poisha, commission_rate_bps=values.get('commission_rate_bps', 1000), auto_release_after_seconds=values.get('auto_release_after_seconds') or 259200, payout_hold_seconds=values.get('payout_hold_seconds') or 86400)
        db.add(escrow)
        db.flush()
    charge = (job.budget_poisha * (values.get('gateway_charge_bps') or 0) + 5000) // 10000
    p = Payment(id=uuid4(), idempotency_key=uuid4().hex, client_user_id=user.id, job_id=job.id, escrow_id=escrow.id, escrow_amount_poisha=job.budget_poisha, gateway_charge_poisha=charge, amount_poisha=job.budget_poisha + charge, expires_at=now() + timedelta(minutes=30))
    p.idempotency_key = gateway.merchant_order_id(p)
    db.add(p)
    db.flush()
    db.commit()  # Keep the reference even if the gateway times out after accepting it.
    result = gateway.initiate(p, user, auth, client_ip)
    url = result['checkout_url']
    p.aggregator_session_id = result['sp_order_id']
    db.add(PaymentEvent(aggregator_event_id=f'checkout:{p.id}', payment_id=p.id, event_type='checkout', payload={'checkout_url': url}, signature_valid=True, processed_at=now()))
    db.commit()
    return {'payment_id': p.id, 'checkout_url': url}


def process(db, data):
    order_id = data.get('order_id')
    if not isinstance(order_id, str) or not order_id or len(order_id) > 128:
        raise HTTPException(400, 'Invalid payment reference')
    p = db.scalar(select(Payment).where(Payment.aggregator_session_id == order_id))
    if p is None:
        raise HTTPException(404, 'Payment not found')
    validated = gateway.validate(order_id)
    job = db.scalar(select(Job).where(Job.id == p.job_id).with_for_update())
    p = db.scalar(select(Payment).where(Payment.id == p.id).with_for_update().execution_options(populate_existing=True))
    valid = gateway.verified(validated, p)
    event_key = f"shurjo:{p.id}:{validated.get('sp_code', 'unknown')}"
    db.execute(insert(PaymentEvent).values(aggregator_event_id=event_key, payment_id=p.id, event_type='validation', payload={k: validated[k] for k in ('sp_code', 'order_id', 'customer_order_id', 'amount', 'currency', 'method') if k in validated}, signature_valid=valid, processed_at=now() if valid else None, processing_error=None if valid else 'Payment not verified; awaiting reconciliation').on_conflict_do_nothing(index_elements=['aggregator_event_id']))
    if p.status == 'pending' and gateway.matches(validated, p) and str(validated.get('sp_code')) in {'1001', '1002'}:
        p.status = 'cancelled' if str(validated['sp_code']) == '1002' else 'failed'
        p.failed_at = now()
    if valid and p.status != 'succeeded':
        escrow = db.scalar(select(Escrow).where(Escrow.id == p.escrow_id).with_for_update())
        other = db.scalar(select(Payment.id).where(Payment.escrow_id == p.escrow_id, Payment.status == 'succeeded', Payment.id != p.id))
        if other:
            raise HTTPException(409, 'Duplicate funding requires manual review')
        db.execute(text("SELECT set_config('app.actor_role', 'system', true)"))
        clearing = account(db, 'aggregator_clearing')
        client = account(db, 'client_funds', owner=p.client_user_id)
        transfer(db, p, 'DEPOSIT', clearing, client, p.amount_poisha)
        if p.gateway_charge_poisha:
            transfer(db, p, 'GATEWAY_CHARGE', client, clearing, p.gateway_charge_poisha)
        p.status, p.succeeded_at = 'succeeded', now()
        p.aggregator_txn_ref = validated['order_id']
        p.instrument = str(validated.get('method', ''))[:40]
        if job.status == 'posted' and escrow.status == 'pending_funding':
            tx = transfer(db, p, 'HOLD', client, account(db, 'job_escrow', job=job.id), p.escrow_amount_poisha)
            escrow.status, escrow.deposited_poisha, escrow.held_poisha, escrow.funded_at = 'held', p.escrow_amount_poisha, p.escrow_amount_poisha, now()
            job.status = 'funded'
            job.moderation_state = 'pending'
            notify(db, p.client_user_id, 'job_funded', job_id=job.id, entity_type='payment', entity_id=p.id,
                   dedupe=f'job_funded:{job.id}')
            db.add(Receipt(kind='client_payment', user_id=p.client_user_id, job_id=job.id, payment_id=p.id, ledger_transaction_id=tx, gross_poisha=p.amount_poisha, gateway_charge_poisha=p.gateway_charge_poisha, net_poisha=p.escrow_amount_poisha))
        else:
            tx = transfer(db, p, 'UNALLOCATED_REFUND', client, account(db, 'client_refund_payable', owner=p.client_user_id), p.escrow_amount_poisha)
            db.add(Refund(idempotency_key=f'late:{p.id}', client_user_id=p.client_user_id, job_id=job.id, escrow_id=escrow.id, original_payment_id=p.id, ledger_transaction_id=tx, amount_poisha=p.escrow_amount_poisha, reason='unallocated_payment', status='manual_review'))
    db.commit()
    return p
