"""The worker dashboard: who may open it and whether the numbers add up.

Runs against the real PostgreSQL database (pg_client); every test is rolled back.
"""

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.core.security import create_access_token
from app.modules.applicants.seed_demo_applicants import _fund
from app.modules.jobs.models import Job
from app.modules.my_dashboard import service
from app.modules.payments import escrow
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.public_profiles.seed_demo_history import _finished_task
from app.modules.users.models import User

NOW = datetime.now(timezone.utc)


def _user(db, name="Test Member", *, worker=False, client=False, verified=True) -> User:
    user = User(
        full_name=name,
        email=f"member-{secrets.token_hex(6)}@example.com",
        mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
        status="active",
        email_verified_at=NOW,
        verification_status="verified" if verified else "pending",
        verified_at=NOW if verified else None,
    )
    db.add(user)
    db.flush()
    if worker:
        db.add(GigWorkerProfile(user_id=user.id))
    if client:
        db.add(ClientProfile(user_id=user.id))
    db.flush()
    return user


def _auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _job(db, client: User, budget_taka=3000) -> Job:
    escrow.actor(db, "client", client.id)
    job = Job(client_user_id=client.id, title=f"Poster {secrets.token_hex(3)}", description="Design a poster",
              budget_poisha=budget_taka * 100,
              category_id=db.execute(text("select min(id) from gig.categories")).scalar_one(),
              duration_value=1, duration_unit="weeks", deadline_at=NOW + timedelta(days=5),
              hire_by_at=NOW + timedelta(days=7), unpaid_expires_at=NOW + timedelta(days=1), is_remote=True,
              moderation_status="good")
    db.add(job)
    db.flush()
    _fund(db, job, client, NOW)
    return job


def _apply(db, job: Job, worker: User, price_taka=2500):
    return db.execute(
        text("""insert into gig.proposals (job_id, client_user_id, job_budget_poisha, worker_user_id, cover_letter,
                                           bid_poisha, delivery_value, delivery_unit)
                values (:job, :client, :budget, :worker, 'I can do it', :bid, 5, 'days') returning id"""),
        {"job": job.id, "client": job.client_user_id, "budget": job.budget_poisha, "worker": worker.id,
         "bid": price_taka * 100},
    ).scalar_one()


def test_needs_a_login(pg_client):
    assert pg_client.get("/dashboard/worker").status_code == 401


def test_clients_without_a_worker_profile_get_403(pg_client, pg_db):
    client = _user(pg_db, client=True)
    assert pg_client.get("/dashboard/worker", headers=_auth(client)).status_code == 403


def test_unverified_workers_still_see_their_own_dashboard(pg_client, pg_db):
    worker = _user(pg_db, worker=True, verified=False)
    response = pg_client.get("/dashboard/worker", headers=_auth(worker))
    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["verified"] is False
    assert "identity verification" in body["profile"]["missing"]
    assert body["earnings"]["total_taka"] == 0
    assert body["reputation"]["rating_average"] is None
    assert len(body["earnings_by_month"]) == 4


def test_applications_active_work_and_escrow(pg_client, pg_db):
    worker = _user(pg_db, worker=True)
    client = _user(pg_db, "Sadia Karim", client=True)
    waiting = _job(pg_db, client)
    _apply(pg_db, waiting, worker, 1800)
    _apply(pg_db, waiting, _user(pg_db, worker=True))  # someone else's application is not mine

    lost = _job(pg_db, client)
    _apply(pg_db, lost, worker)
    other = _apply(pg_db, lost, _user(pg_db, worker=True))
    escrow.hire(pg_db, client.id, lost.id, other)

    won = _job(pg_db, client)
    mine = _apply(pg_db, won, worker, 2800)
    escrow.hire(pg_db, client.id, won.id, mine)

    body = pg_client.get("/dashboard/worker", headers=_auth(worker)).json()
    assert body["pending_applications"] == 1
    statuses = {a["job_id"]: (a["status"], a["rejection_reason"]) for a in body["applications"]}
    assert statuses[str(waiting.id)] == ("pending", None)
    assert statuses[str(lost.id)] == ("rejected", "another_worker_hired")
    assert statuses[str(won.id)] == ("accepted", None)
    assert body["applications"][0]["status"] == "pending"  # waiting answers come first

    [active] = body["active_work"]
    assert active["job_id"] == str(won.id)
    assert active["secured_taka"] == 2800
    assert active["client"]["full_name"] == "Sadia Karim" and active["client"]["verified"] is True
    assert body["earnings"]["pending_in_escrow_taka"] == 2800
    assert body["next_delivery_at"] is not None


def test_earnings_by_month_and_reputation(pg_db):
    worker = _user(pg_db, worker=True)
    client = _user(pg_db, client=True)
    now = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    # _finished_task dates its jobs relative to its own "now"; use the same fixed day here
    for price, days_ago, rating, on_time in ((3000, 5, 5, True), (1000, 10, 4, False), (2000, 40, 5, True)):
        task = (None, None, f"Old job {secrets.token_hex(3)}", "Design", price, days_ago, on_time,
                (rating, "Good work", []), (5, "Nice client", []))
        assert _finished_task(pg_db, client.id, worker.id, task, now)

    body = service.worker_dashboard(pg_db, worker.id, now)
    assert body["earnings"]["this_month_taka"] == 4000  # Dec 15 and Dec 10
    assert body["earnings"]["last_month_taka"] == 2000  # Nov 10
    assert body["earnings"]["change_percent"] == 100
    assert body["earnings"]["total_taka"] == 6000
    assert [m["month"] for m in body["earnings_by_month"]] == ["Sep 2026", "Oct 2026", "Nov 2026", "Dec 2026"]
    assert [m["amount_taka"] for m in body["earnings_by_month"]] == [0, 0, 2000, 4000]
    assert body["applications"] == []  # finished work is counted in earnings, not listed as an application
    assert body["reputation"]["completed_projects"] == 3
    assert body["reputation"]["rating_average"] == 4.7
    assert body["reputation"]["on_time_delivery"] == "67%"


def test_profile_completeness(pg_client, pg_db):
    worker = _user(pg_db, worker=True)
    pg_db.execute(text("update gig.gig_worker_profiles set bio = 'I design logos' where user_id = :id"),
                  {"id": worker.id})
    body = pg_client.get("/dashboard/worker", headers=_auth(worker)).json()
    assert body["profile"]["completeness_percent"] == 40  # bio + verified
    assert body["profile"]["missing"] == ["your area", "your skills", "a portfolio project"]
