"""End to end with brand-new accounts: the dashboards' money numbers follow the payments module exactly.

A new client and a new worker go through the real HTTP endpoints of every feature involved:
payments (checkout, the shurjoPay return, start, complete, approve, cancel), worker tasks (apply)
and applicants (hire). Only the call out to the shurjoPay sandbox is replaced, the same way the
payments module's own tests do it. After each step the client summary and the worker dashboard
must show what the escrow record says.
"""

import secrets
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.modules.catalog.models import Category
from app.modules.jobs.models import Job
from app.modules.payments import escrow, service
from app.modules.payments.models import Escrow, Payment
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User


def _account(db, *, client: bool) -> User:
    user = User(full_name="Fresh Account", email=f"fresh-{secrets.token_hex(8)}@example.com",
                mobile_e164=f"+88017{secrets.randbelow(10**8):08d}", status="active",
                email_verified_at=service.now(), verification_status="verified", verified_at=service.now())
    db.add(user)
    db.flush()
    db.add((ClientProfile if client else GigWorkerProfile)(user_id=user.id))
    db.flush()
    return user


def _auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def sandbox(monkeypatch):
    """Stand in for the shurjoPay sandbox, answering 'paid' for whatever payment is checked."""
    payments: dict[str, Payment] = {}

    def initiate(p, *args):
        payments[p.aggregator_session_id or f"NOK-{p.id.hex}"] = p
        return {"sp_order_id": f"NOK-{p.id.hex}", "checkout_url": "https://sandbox.shurjopayment.com/checkout"}

    def validate(order_id):
        p = payments[order_id]
        return {"order_id": order_id, "customer_order_id": p.idempotency_key, "sp_code": "1000",
                "currency": "BDT", "amount": str(p.amount_poisha / 100), "method": "sandbox"}

    monkeypatch.setattr(service.gateway, "authenticate", lambda: {"token": "test-token"})
    monkeypatch.setattr(service.gateway, "initiate", initiate)
    monkeypatch.setattr(service.gateway, "validate", validate)


def _posted_job(db, client: User, budget_taka: int) -> Job:
    job = Job(client_user_id=client.id, category_id=db.scalar(select(Category.id).limit(1)),
              title=f"Real job {secrets.token_hex(3)}", description="Design a logo for my shop",
              budget_poisha=budget_taka * 100, duration_value=3, duration_unit="days",
              deadline_at=service.now() + timedelta(days=5), hire_by_at=service.now() + timedelta(days=7),
              unpaid_expires_at=service.now() + timedelta(days=2), is_remote=True)
    escrow.actor(db, "client", client.id)
    db.add(job)
    db.commit()
    return job


def _pay(api, db, client: User, job: Job) -> Payment:
    """The client pays through the real checkout endpoint and shurjoPay sends them back."""
    started = api.post(f"/payments/jobs/{job.id}/checkout", headers=_auth(client))
    assert started.status_code == 200, started.text
    payment = db.get(Payment, UUID(str(started.json()["payment_id"])))
    returned = api.get("/payments/return", params={"order_id": payment.aggregator_session_id}, follow_redirects=False)
    assert returned.status_code == 303, returned.text
    db.refresh(payment)
    assert payment.status == "succeeded"
    return payment


def _escrow(db, job: Job) -> Escrow:
    row = db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    db.refresh(row)
    return row


def test_full_job_life_with_new_accounts(pg_client, pg_db, sandbox):
    db, api = pg_db, pg_client
    client, worker = _account(db, client=True), _account(db, client=False)
    job = _posted_job(db, client, 2000)

    summary = api.get("/client/summary", headers=_auth(client)).json()
    assert summary["in_escrow_taka"] == 0 and summary["active_projects"] == 0

    _pay(api, db, client, job)
    e = _escrow(db, job)
    summary = api.get("/client/summary", headers=_auth(client)).json()
    assert summary["in_escrow_taka"] * 100 == e.held_poisha == 200000
    assert summary["active_projects"] == 1 and summary["funded_projects"] == 1
    assert [a["kind"] for a in summary["activity"]] == ["funded"]

    # the worker finds it and applies through the worker tasks module
    applied = api.post(f"/worker/tasks/{job.id}/apply", json={"message": "I can do this"}, headers=_auth(worker))
    assert applied.status_code == 201, applied.text
    assert api.get("/client/summary", headers=_auth(client)).json()["new_proposals"] == 1
    dash = api.get("/dashboard/worker", headers=_auth(worker)).json()
    assert dash["pending_applications"] == 1 and dash["earnings"]["pending_in_escrow_taka"] == 0

    # the client hires from the applicants page
    applicants = api.get(f"/client/jobs/{job.id}/applicants", headers=_auth(client)).json()
    [applicant] = applicants["applicants"]
    assert applicant["can_hire"] is True
    hired = api.post(f"/client/jobs/{job.id}/applicants/{applicant['proposal_id']}/hire", headers=_auth(client))
    assert hired.status_code == 200, hired.text
    e = _escrow(db, job)
    dash = api.get("/dashboard/worker", headers=_auth(worker)).json()
    assert dash["earnings"]["pending_in_escrow_taka"] * 100 == e.agreed_price_poisha == e.held_poisha
    assert dash["active_work"][0]["job_id"] == str(job.id)
    assert api.get("/client/summary", headers=_auth(client)).json()["in_escrow_taka"] * 100 == e.held_poisha

    # the worker starts and delivers in the payments workspace
    assert api.post(f"/payments/jobs/{job.id}/start", headers=_auth(worker)).status_code == 200
    assert api.post(f"/payments/jobs/{job.id}/complete", json={"note": "Logo files attached"},
                    headers=_auth(worker)).status_code == 200
    dash = api.get("/dashboard/worker", headers=_auth(worker)).json()
    assert dash["active_work"][0]["status"] == "completed"  # delivered, still waiting for the client
    assert dash["earnings"]["total_taka"] == 0

    # the client approves: escrow pays the worker (minus commission) and nothing stays held
    assert api.post(f"/payments/jobs/{job.id}/approve", headers=_auth(client)).status_code == 200
    e = _escrow(db, job)
    assert e.held_poisha == 0 and e.released_to_worker_poisha > 0
    dash = api.get("/dashboard/worker", headers=_auth(worker)).json()
    assert dash["earnings"]["total_taka"] * 100 == e.released_to_worker_poisha
    assert dash["earnings"]["this_month_taka"] * 100 == e.released_to_worker_poisha
    assert dash["earnings"]["pending_in_escrow_taka"] == 0 and dash["active_work"] == []
    assert dash["reputation"]["completed_projects"] == 1
    summary = api.get("/client/summary", headers=_auth(client)).json()
    assert summary["in_escrow_taka"] == 0 and summary["active_projects"] == 0
    assert summary["tasks_completed"] == 1
    assert summary["spent_taka"] * 100 == e.deposited_poisha - e.refunded_poisha == e.agreed_price_poisha


def test_cancelled_job_refunds_and_counts_nothing(pg_client, pg_db, sandbox):
    db, api = pg_db, pg_client
    client = _account(db, client=True)
    job = _posted_job(db, client, 1500)
    _pay(api, db, client, job)
    assert api.get("/client/summary", headers=_auth(client)).json()["in_escrow_taka"] == 1500

    assert api.post(f"/payments/jobs/{job.id}/cancel-refund", headers=_auth(client)).status_code == 200
    e = _escrow(db, job)
    assert e.held_poisha == 0 and e.refunded_poisha == e.deposited_poisha
    summary = api.get("/client/summary", headers=_auth(client)).json()
    assert summary["in_escrow_taka"] == 0 and summary["spent_taka"] == 0 and summary["active_projects"] == 0


def test_hiring_from_the_payments_workspace_gives_the_same_numbers(pg_client, pg_db, sandbox):
    """The escrow page has its own Hire button; the dashboards must agree whichever one is used."""
    db, api = pg_db, pg_client
    client, worker = _account(db, client=True), _account(db, client=False)
    job = _posted_job(db, client, 1200)
    _pay(api, db, client, job)
    applied = api.post(f"/worker/tasks/{job.id}/apply", json={"message": "Happy to help"}, headers=_auth(worker))
    proposal_id = applied.json()["application_id"]
    hired = api.post(f"/payments/jobs/{job.id}/hire", json={"proposal_id": proposal_id}, headers=_auth(client))
    assert hired.status_code == 200, hired.text
    e = _escrow(db, job)
    assert api.get("/client/summary", headers=_auth(client)).json()["in_escrow_taka"] * 100 == e.held_poisha
    dash = api.get("/dashboard/worker", headers=_auth(worker)).json()
    assert dash["earnings"]["pending_in_escrow_taka"] * 100 == e.agreed_price_poisha
