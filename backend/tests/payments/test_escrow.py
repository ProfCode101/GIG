"""Real PostgreSQL lifecycle checks. Every test rolls back its records."""
import secrets
from datetime import timedelta
from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy import select, func

from app.modules.jobs.models import Job
from app.modules.proposals.models import Proposal
from app.modules.users.models import User
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.catalog.models import Category
from app.modules.payments import escrow, service
from app.modules.payments.models import Escrow, Payment, LedgerAccount, LedgerEntry, LedgerTransaction, Refund, Receipt, Payout


@pytest.fixture
def funded(pg_db, monkeypatch):
    db = pg_db
    def user(client=False):
        u = User(full_name='Escrow sandbox tester', email=f'escrow-{secrets.token_hex(8)}@example.com',
                 mobile_e164=f'+88017{secrets.randbelow(10**8):08d}', status='active',
                 verification_status='verified', verified_at=service.now())
        db.add(u); db.flush()
        db.add((ClientProfile if client else GigWorkerProfile)(user_id=u.id))
        db.flush()
        return u
    client, worker, outsider = user(True), user(), user(True)
    job = Job(client_user_id=client.id, category_id=db.scalar(select(Category.id).limit(1)),
              title='Sandbox escrow test', description='Test completed work', budget_poisha=100000,
              duration_value=1, duration_unit='days', deadline_at=service.now()+timedelta(days=1),
              hire_by_at=service.now()+timedelta(days=3), unpaid_expires_at=service.now()+timedelta(days=2), is_remote=True)
    escrow.actor(db, 'client', client.id)
    db.add(job); db.commit()
    monkeypatch.setattr(service.gateway, 'authenticate', lambda: {'token': 'test-token'})
    def initiate(p, *args):
        return {'sp_order_id': f'NOK-{p.id.hex}', 'checkout_url': 'https://sandbox.shurjopayment.com/checkout'}
    monkeypatch.setattr(service.gateway, 'initiate', initiate)
    result = service.checkout(db, client, job.id)
    p = db.get(Payment, UUID(str(result['payment_id'])))
    monkeypatch.setattr(service.gateway, 'validate', lambda _: {
        'order_id': p.aggregator_session_id, 'customer_order_id': p.idempotency_key,
        'sp_code': '1000', 'currency': 'BDT', 'amount': str(p.amount_poisha / 100), 'method': 'sandbox'})
    service.process(db, {'order_id': p.aggregator_session_id})
    pr = Proposal(job_id=job.id, client_user_id=client.id, worker_user_id=worker.id,
                  job_budget_poisha=job.budget_poisha, cover_letter='I can do this work', bid_poisha=80000,
                  delivery_value=1, delivery_unit='days')
    escrow.actor(db, 'worker', worker.id)
    db.add(pr); db.commit()
    return db, client, worker, outsider, job, pr


def balance(db, kind, owner=None, job=None):
    return db.scalar(select(LedgerAccount.balance_poisha).where(LedgerAccount.type == kind,
                     LedgerAccount.owner_user_id == owner, LedgerAccount.job_id == job)) or 0


def assert_balanced(db, job_id):
    rows = db.execute(select(LedgerEntry.transaction_id, func.sum(LedgerEntry.amount_poisha))
                      .join(LedgerTransaction).where(LedgerTransaction.job_id == job_id)
                      .group_by(LedgerEntry.transaction_id)).all()
    assert rows and all(total == 0 for _, total in rows)


def test_complete_approval_and_idempotent_payout(funded):
    db, c, w, other, job, pr = funded
    escrow.hire(db, c.id, job.id, pr.id)
    assert job.status == 'assigned'
    e = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    assert e.held_poisha == e.agreed_price_poisha == 80000
    refund = db.scalar(select(Refund).where(Refund.job_id == job.id))
    assert refund.amount_poisha == 20000 and refund.status == 'succeeded'
    escrow.start(db, w.id, job.id)
    escrow.complete(db, w.id, job.id, 'Finished the requested work')
    assert job.status == 'completed' and job.auto_release_at is None
    with pytest.raises(HTTPException):
        escrow.approve(db, other.id, job.id)
    with pytest.raises(HTTPException):
        escrow.payout(db, w.id, job.id)
    escrow.approve(db, c.id, job.id)
    commission = (80000 * e.commission_rate_bps + 5000) // 10000
    net = 80000 - commission
    assert job.status == 'payment_released' and e.status == 'released'
    assert e.held_poisha == 0 and e.released_to_worker_poisha == net
    assert balance(db, 'job_escrow', job=job.id) == 0
    assert balance(db, 'worker_payable', owner=w.id) == net
    escrow.approve(db, c.id, job.id)  # repeated client click
    payout = escrow.payout(db, w.id, job.id)
    assert payout.status == 'succeeded' and payout.amount_poisha == net
    assert payout.aggregator_payout_ref.startswith('SIMULATED-')
    assert escrow.payout(db, w.id, job.id).id == payout.id
    assert balance(db, 'worker_payable', owner=w.id) == 0
    assert balance(db, 'payout_in_transit', owner=w.id) == 0
    assert db.scalar(select(func.count()).select_from(Payout).where(Payout.id == payout.id)) == 1
    assert db.scalar(select(func.count()).select_from(Receipt).where(Receipt.job_id == job.id, Receipt.kind == 'worker_release')) == 1
    assert_balanced(db, job.id)


@pytest.mark.parametrize('hired', [False, True])
def test_cancel_refunds_remaining_budget_once(funded, hired):
    db, c, w, other, job, pr = funded
    if hired:
        escrow.hire(db, c.id, job.id, pr.id)
    with pytest.raises(HTTPException):
        escrow.cancel(db, other.id, job.id)
    escrow.cancel(db, c.id, job.id)
    escrow.cancel(db, c.id, job.id)
    e = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    assert e.status == 'refunded' and e.refunded_poisha == e.deposited_poisha == 100000
    assert e.held_poisha == 0 and job.status == 'cancelled'
    assert db.scalar(select(func.sum(Refund.amount_poisha)).where(Refund.job_id == job.id)) == 100000
    assert balance(db, 'job_escrow', job=job.id) == 0
    assert balance(db, 'client_refund_payable', owner=c.id) == 0
    assert_balanced(db, job.id)


def test_work_cannot_be_started_or_released_by_wrong_actor(funded):
    db, c, w, other, job, pr = funded
    with pytest.raises(HTTPException):
        escrow.approve(db, c.id, job.id)
    escrow.hire(db, c.id, job.id, pr.id)
    with pytest.raises(HTTPException):
        escrow.start(db, c.id, job.id)
    with pytest.raises(HTTPException):
        escrow.complete(db, w.id, job.id, 'Not started')
    escrow.start(db, w.id, job.id)
    with pytest.raises(HTTPException):
        escrow.cancel(db, c.id, job.id)
    e = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    e.status, e.frozen_at = 'frozen', service.now()
    db.commit()
    with pytest.raises(HTTPException):
        escrow.complete(db, w.id, job.id, 'Frozen escrow')


def test_late_payment_refund_recovery(funded):
    db, c, w, other, job, pr = funded
    # Simulate an existing late-payment refund liability without calling a real payout API.
    p = db.scalar(select(Payment).where(Payment.job_id == job.id))
    e = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    escrow.account(db, 'aggregator_clearing')
    tx = escrow.transfer(db, p, 'UNALLOCATED_REFUND', escrow.account(db, 'job_escrow', job=job.id),
                         escrow.account(db, 'client_refund_payable', owner=c.id), 100000)
    e.held_poisha, e.refunded_poisha, e.status, e.settled_at = 0, 100000, 'refunded', service.now()
    r = Refund(idempotency_key=f'test-late:{p.id}', client_user_id=c.id, job_id=job.id, escrow_id=e.id,
               original_payment_id=p.id, ledger_transaction_id=tx, amount_poisha=100000,
               reason='unallocated_payment', status='manual_review')
    db.add(r); db.commit()
    with pytest.raises(HTTPException):
        escrow.settle_pending_refund(db, other.id, job.id, r.id)
    escrow.settle_pending_refund(db, c.id, job.id, r.id)
    escrow.settle_pending_refund(db, c.id, job.id, r.id)
    assert r.status == 'succeeded' and r.aggregator_refund_ref.startswith('SIMULATED-')
    assert balance(db, 'client_refund_payable', owner=c.id) == 0
    assert_balanced(db, job.id)


def test_authenticated_api_lifecycle(pg_client, funded, monkeypatch):
    from app.core.config import settings
    from app.core.security import create_access_token
    monkeypatch.setattr(settings, 'JWT_SECRET_KEY', 'escrow-api-test-signing-secret')
    db, c, w, other, job, pr = funded
    def headers(user):
        return {'Authorization': f'Bearer {create_access_token(user.id)}'}
    path = f'/payments/jobs/{job.id}'
    assert pg_client.get(path + '/escrow').status_code == 401
    assert pg_client.get(path + '/escrow', headers=headers(other)).status_code == 404
    hired = pg_client.post(path + '/hire', json={'proposal_id': str(pr.id)}, headers=headers(c))
    assert hired.status_code == 200, hired.text
    assert hired.json()['job_status'] == 'assigned'
    assert pg_client.post(path + '/start', headers=headers(c)).status_code == 404
    assert pg_client.post(path + '/start', headers=headers(w)).status_code == 200
    assert pg_client.post(path + '/complete', json={'note': '  '}, headers=headers(w)).status_code == 422
    assert pg_client.post(path + '/complete', json={'note': 'Completed translation'}, headers=headers(w)).status_code == 200
    assert pg_client.post(path + '/approve', headers=headers(w)).status_code == 404
    approved = pg_client.post(path + '/approve', headers=headers(c))
    assert approved.status_code == 200, approved.text
    assert approved.json()['escrow_status'] == 'released'
    paid = pg_client.post(path + '/simulate-payout', headers=headers(w))
    assert paid.status_code == 200, paid.text
    assert paid.json()['payout_status'] == 'succeeded' and paid.json()['simulation'] is True
    assert pg_client.post(path + '/simulate-payout', headers=headers(w)).status_code == 200
    jobs = pg_client.get('/payments/worker-jobs', headers=headers(w)).json()
    assert str(job.id) in {row['id'] for row in jobs}


def test_demo_verified_worker_is_hirable(funded, monkeypatch):
    from app.modules.verification import service as verification
    db, c, w, other, job, pr = funded
    w.verification_status, w.verified_at = 'not_submitted', None
    w.email_verified_at = service.now()
    db.commit()
    monkeypatch.setenv('VERIFICATION_DEMO_ENABLED', '1')
    monkeypatch.setattr(verification.verification_store, 'is_demo_verified', lambda uid, *, email_verified: uid == w.id and email_verified)
    escrow.hire(db, c.id, job.id, pr.id)
    assert job.status == 'assigned'
    db.refresh(w)
    assert w.verification_status == 'not_submitted' and w.verified_at is None


def test_demo_disabled_worker_cannot_be_hired(funded, monkeypatch):
    db, c, w, other, job, pr = funded
    w.verification_status, w.verified_at = 'not_submitted', None
    db.commit()
    monkeypatch.setenv('VERIFICATION_DEMO_ENABLED', '0')
    with pytest.raises(HTTPException) as err:
        escrow.hire(db, c.id, job.id, pr.id)
    assert err.value.status_code == 409


@pytest.mark.parametrize('verdict', ['good', 'suspicious', 'bad'])
def test_gemini_queue_persists_verdict_after_funding(funded, monkeypatch, verdict):
    from contextlib import contextmanager
    from app.core.config import settings
    from app.integrations.gemini import Verdict
    from app.modules.moderation import service as moderation
    db, c, w, other, job, pr = funded
    assert job.moderation_state == 'pending' and job.moderation_status is None
    @contextmanager
    def factory():
        yield db
    calls = []
    def classify(title, description):
        calls.append((title, description))
        return Verdict(status=verdict, reason='Example reason')
    monkeypatch.setattr(settings, 'GEMINI_API_KEY', 'fake-test-key')
    monkeypatch.setattr(moderation, 'classify', classify)
    assert moderation.run_one(factory, only_job_id=job.id)
    db.refresh(job)
    assert job.moderation_status == verdict and job.moderation_state == 'completed'
    assert job.moderation_checked_at is not None and job.moderation_attempts == 1
    assert not moderation.run_one(factory, only_job_id=job.id)
    assert calls == [(job.title, job.description)]


def test_moderation_failure_retries_without_fabricating_verdict(funded, monkeypatch):
    from contextlib import contextmanager
    from app.core.config import settings
    from app.integrations.gemini import ModerationUnavailable, Verdict
    from app.modules.moderation import service as moderation
    db, c, w, other, job, pr = funded
    @contextmanager
    def factory():
        yield db
    monkeypatch.setattr(settings, 'GEMINI_API_KEY', 'fake-test-key')
    def unavailable(*_):
        raise ModerationUnavailable('gemini_http_429')
    monkeypatch.setattr(moderation, 'classify', unavailable)
    assert moderation.run_one(factory, only_job_id=job.id)
    db.refresh(job)
    assert job.moderation_status is None and job.moderation_state == 'failed'
    assert job.moderation_error == 'gemini_http_429'
    assert not moderation.run_one(factory, only_job_id=job.id)  # backoff
    job.moderation_started_at = service.now() - timedelta(minutes=2)
    db.commit()
    monkeypatch.setattr(moderation, 'classify', lambda *_: Verdict(status='suspicious', reason='Needs review'))
    assert moderation.run_one(factory, only_job_id=job.id)
    db.refresh(job)
    assert job.moderation_status == 'suspicious' and job.moderation_attempts == 2


@pytest.mark.parametrize('verdict', [None, 'good', 'suspicious', 'bad'])
def test_worker_visibility_and_owner_moderation_dashboard(pg_client, funded, monkeypatch, verdict):
    from app.core.config import settings
    from app.core.security import create_access_token
    monkeypatch.setattr(settings, 'JWT_SECRET_KEY', 'moderation-api-test-key')
    db, c, w, other, job, pr = funded
    job.moderation_status = verdict
    job.moderation_reason = 'A test classification reason' if verdict else None
    job.moderation_state = 'completed' if verdict else 'pending'
    db.commit()
    def headers(user):
        return {'Authorization': f'Bearer {create_access_token(user.id)}'}
    worker, owner = headers(w), headers(c)
    allowed = verdict != 'bad'
    feed = pg_client.get('/worker/tasks', headers=worker)
    assert (str(job.id) in {j['id'] for j in feed.json()['items']}) is allowed
    assert pg_client.get(f'/worker/tasks/{job.id}', headers=worker).status_code == (200 if allowed else 404)
    assert pg_client.get(f'/jobs/{job.id}', headers=worker).status_code == (200 if allowed else 404)
    assert pg_client.get(f'/worker/applications/{pr.id}', headers=worker).status_code == (200 if allowed else 404)
    applications = pg_client.get('/worker/applications', headers=worker).json()
    assert (str(pr.id) in {r['application_id'] for r in applications['items']}) is allowed
    generic = pg_client.get('/jobs?limit=100', headers=worker).json()
    assert (str(job.id) in {j['id'] for j in generic}) is allowed
    assert pg_client.get(f'/jobs/{job.id}', headers=owner).status_code == 200
    dashboard = pg_client.get('/payments/mine', headers=owner).json()
    own = next(j for j in dashboard if j['id'] == str(job.id))
    assert own['moderation_status'] == verdict
    if not allowed:
        assert pg_client.post(f'/worker/tasks/{job.id}/apply', json={'message': 'Apply to hidden job'}, headers=worker).status_code == 404
        assert pg_client.post(f'/payments/jobs/{job.id}/hire', json={'proposal_id': str(pr.id)}, headers=owner).status_code == 409
        assert pg_client.post(f'/payments/jobs/{job.id}/retry-moderation', headers=owner).status_code in {409, 503}


@pytest.mark.parametrize('cancel_before_start', [False, True])
def test_lifecycle_with_textual_sql_autoflush(funded, monkeypatch, cancel_before_start):
    """Reproduce container SQLAlchemy behavior: even text queries trigger a flush."""
    db, c, w, other, job, pr = funded
    execute, scalar = db.execute, db.scalar

    def autoflush_execute(*args, **kwargs):
        if db.autoflush:
            db.flush()
        return execute(*args, **kwargs)

    def autoflush_scalar(*args, **kwargs):
        if db.autoflush:
            db.flush()
        return scalar(*args, **kwargs)

    monkeypatch.setattr(db, 'execute', autoflush_execute)
    monkeypatch.setattr(db, 'scalar', autoflush_scalar)
    escrow.hire(db, c.id, job.id, pr.id)
    db.refresh(job)
    assert job.status == 'assigned' and job.hired_worker_user_id == w.id
    assert job.hired_proposal_id == pr.id and job.hired_proposal_status == 'accepted'
    if cancel_before_start:
        escrow.cancel(db, c.id, job.id)
        assert job.status == 'cancelled'
    else:
        escrow.start(db, w.id, job.id)
        escrow.complete(db, w.id, job.id, 'Completed work under strict autoflush')
        escrow.approve(db, c.id, job.id)
        assert job.status == 'payment_released'
        assert escrow.payout(db, w.id, job.id).status == 'succeeded'
    assert_balanced(db, job.id)


def test_websocket_chat_tickets_membership_and_completion_lock(pg_client, funded, monkeypatch):
    from app.core.config import settings
    from app.core.security import create_access_token
    from app.modules.chat import service as chat
    from app.modules.chat.models import Message
    from starlette.websockets import WebSocketDisconnect
    from uuid import uuid4
    monkeypatch.setattr(settings, 'JWT_SECRET_KEY', 'chat-api-test-secret')
    monkeypatch.setattr(settings, 'CHAT_ALLOWED_ORIGINS', 'http://localhost:5173')
    db, c, w, outsider, job, pr = funded
    def headers(user):
        return {'Authorization': f'Bearer {create_access_token(user.id)}'}
    path = f'/chat/jobs/{job.id}'
    assert pg_client.get(path, headers=headers(c)).status_code == 404
    escrow.hire(db, c.id, job.id, pr.id)
    assert pg_client.get(path, headers=headers(outsider)).status_code == 404
    assert pg_client.post(path+'/ticket', headers=headers(outsider)).status_code == 404
    assert pg_client.get(path).status_code == 401
    raw = pg_client.post(path+'/ticket', headers=headers(c)).json()['ticket']
    message_id = str(uuid4())
    with pg_client.websocket_connect(path+'/ws', subprotocols=['chat', 'ticket.'+raw], headers={'origin': 'http://localhost:5173'}) as socket:
        assert socket.receive_json()['writable'] is True
        socket.send_json({'id': message_id, 'body': 'Hello hired worker', 'sender_id': str(outsider.id)})
        assert socket.receive_json() == {'type': 'ack', 'id': message_id}
        packet = socket.receive_json()
        assert packet['messages'][0]['sender_id'] == str(c.id)
        socket.send_json({'id': message_id, 'body': 'Hello hired worker'})
        assert socket.receive_json()['type'] == 'ack'
    assert db.scalar(select(func.count()).select_from(Message).where(Message.id == UUID(message_id))) == 1
    with pytest.raises(WebSocketDisconnect):
        with pg_client.websocket_connect(path+'/ws', subprotocols=['chat', 'ticket.'+raw], headers={'origin': 'http://localhost:5173'}):
            pass
    escrow.start(db, w.id, job.id)
    escrow.complete(db, w.id, job.id, 'Work finished')
    history = pg_client.get(path, headers=headers(w))
    assert history.status_code == 200 and history.json()['writable'] is False
    assert history.json()['messages'][0]['body'] == 'Hello hired worker'
    with pytest.raises(HTTPException) as exc:
        chat.send(db, job.id, w.id, uuid4(), 'Too late')
    assert exc.value.status_code == 409
    new_ticket = pg_client.post(path+'/ticket', headers=headers(w)).json()['ticket']
    with pytest.raises(WebSocketDisconnect):
        with pg_client.websocket_connect(path+'/ws', subprotocols=['chat', 'ticket.'+new_ticket], headers={'origin': 'https://untrusted.example'}):
            pass
