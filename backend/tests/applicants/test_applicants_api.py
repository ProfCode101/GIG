"""View applicants and hire one: who may do it, what the client sees, and who gets told.

Runs against the real PostgreSQL database (pg_client); every test is rolled back.
"""

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from app.core.security import create_access_token
from app.modules.applicants.seed_demo_applicants import _fund
from app.modules.jobs.models import Job
from app.modules.payments import escrow
from app.modules.payments.models import Escrow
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


def _job(db, client: User, *, funded=True, budget_taka=3000) -> Job:
    escrow.actor(db, "client", client.id)
    job = Job(client_user_id=client.id, title=f"Logo {secrets.token_hex(3)}", description="Design a logo",
              budget_poisha=budget_taka * 100, category_id=db.execute(text("select min(id) from gig.categories")).scalar_one(),
              duration_value=1, duration_unit="weeks", deadline_at=NOW + timedelta(days=5),
              hire_by_at=NOW + timedelta(days=7), unpaid_expires_at=NOW + timedelta(days=1), is_remote=True,
              moderation_status="good")
    db.add(job)
    db.flush()
    if funded:
        _fund(db, job, client, NOW)
    return job


def _apply(db, job: Job, worker: User, price_taka=2500) -> str:
    return str(db.execute(
        text("""insert into gig.proposals (job_id, client_user_id, job_budget_poisha, worker_user_id, cover_letter,
                                           bid_poisha, delivery_value, delivery_unit)
                values (:job, :client, :budget, :worker, 'I can do it', :bid, 5, 'days') returning id"""),
        {"job": job.id, "client": job.client_user_id, "budget": job.budget_poisha, "worker": worker.id,
         "bid": price_taka * 100},
    ).scalar_one())


def _notifications(db, user: User) -> list[str]:
    return list(db.execute(text("select type_code from gig.notifications where user_id = :id order by created_at"),
                           {"id": user.id}).scalars())


def test_needs_a_login(pg_client):
    assert pg_client.get("/client/jobs").status_code == 401


def test_unverified_clients_are_blocked(pg_client, pg_db):
    client = _user(pg_db, client=True, verified=False)
    assert pg_client.get("/client/jobs", headers=_auth(client)).status_code == 403


def test_only_the_jobs_own_client_can_see_or_hire(pg_client, pg_db):
    client = _user(pg_db, client=True)
    stranger = _user(pg_db, client=True)
    worker = _user(pg_db, worker=True)
    job = _job(pg_db, client)
    proposal = _apply(pg_db, job, worker)
    headers = _auth(stranger)
    assert pg_client.get(f"/client/jobs/{job.id}/applicants", headers=headers).status_code == 403
    assert pg_client.post(f"/client/jobs/{job.id}/applicants/{proposal}/hire", headers=headers).status_code == 403
    assert pg_client.get(f"/client/jobs/{job.id}/applicants", headers=_auth(worker)).status_code == 403
    missing = "00000000-0000-0000-0000-000000000000"
    assert pg_client.get(f"/client/jobs/{missing}/applicants", headers=_auth(client)).status_code == 404


def test_my_jobs_lists_applicant_counts(pg_client, pg_db):
    client = _user(pg_db, client=True)
    job = _job(pg_db, client)
    _job(pg_db, _user(pg_db, client=True))  # someone else's job
    for _ in range(3):
        _apply(pg_db, job, _user(pg_db, worker=True))
    body = pg_client.get("/client/jobs", headers=_auth(client)).json()
    assert body["total"] == 1
    assert body["items"][0]["pending_applicants"] == 3
    assert body["items"][0]["status"] == "funded"


def test_applicants_show_rating_history_and_who_can_be_hired(pg_client, pg_db):
    client = _user(pg_db, client=True)
    old_client = _user(pg_db, client=True)
    pro = _user(pg_db, "Tahmid Hasan", worker=True)
    newcomer = _user(pg_db, "Lamia Sultana", worker=True)
    unverified = _user(pg_db, "Nadia Rahman", worker=True, verified=False)
    task = (None, None, "Old poster", "Design", 1000, 20, True, (4, "Good", []), (5, "Nice", []))
    assert _finished_task(pg_db, old_client.id, pro.id, task, NOW)
    job = _job(pg_db, client)
    for worker in (pro, newcomer, unverified):
        _apply(pg_db, job, worker)

    body = pg_client.get(f"/client/jobs/{job.id}/applicants", headers=_auth(client)).json()
    assert body["can_hire"] is True
    people = {a["full_name"]: a for a in body["applicants"]}
    assert people["Tahmid Hasan"]["rating_average"] == 4.0
    assert people["Tahmid Hasan"]["rating_count"] == 1
    assert people["Tahmid Hasan"]["completed_tasks"] == 1
    assert people["Lamia Sultana"]["rating_average"] is None
    assert people["Lamia Sultana"]["can_hire"] is True
    assert people["Nadia Rahman"]["verified"] is False
    assert people["Nadia Rahman"]["can_hire"] is False


def test_hire_one_closes_and_notifies_the_rest(pg_client, pg_db):
    client = _user(pg_db, client=True)
    chosen, other1, other2 = (_user(pg_db, worker=True) for _ in range(3))
    job = _job(pg_db, client, budget_taka=3000)
    proposal = _apply(pg_db, job, chosen, price_taka=2800)
    for other in (other1, other2):
        _apply(pg_db, job, other)

    response = pg_client.post(f"/client/jobs/{job.id}/applicants/{proposal}/hire", headers=_auth(client))
    assert response.status_code == 200
    body = response.json()
    assert body["notified"] == 3
    assert body["job"]["status"] == "assigned"
    assert body["job"]["hired_worker"]["user_id"] == str(chosen.id)
    assert body["can_hire"] is False
    statuses = {a["worker_id"]: (a["status"], a["rejection_reason"]) for a in body["applicants"]}
    assert statuses[str(chosen.id)] == ("accepted", None)
    assert statuses[str(other1.id)] == ("rejected", "another_worker_hired")
    assert statuses[str(other2.id)] == ("rejected", "another_worker_hired")
    assert _notifications(pg_db, chosen) == ["hired"]
    assert _notifications(pg_db, other1) == ["proposal_rejected"]
    assert _notifications(pg_db, other2) == ["proposal_rejected"]
    # the teammates' escrow code ran: the agreed price is held, the 200 taka difference went back
    e = pg_db.scalar(select(Escrow).where(Escrow.job_id == job.id))
    assert e.agreed_price_poisha == 280000 and e.held_poisha == 280000


def test_pressing_hire_twice_is_harmless_and_a_second_hire_is_refused(pg_client, pg_db):
    client = _user(pg_db, client=True)
    first, second = _user(pg_db, worker=True), _user(pg_db, worker=True)
    job = _job(pg_db, client)
    p1, p2 = _apply(pg_db, job, first), _apply(pg_db, job, second)
    headers = _auth(client)
    assert pg_client.post(f"/client/jobs/{job.id}/applicants/{p1}/hire", headers=headers).status_code == 200
    again = pg_client.post(f"/client/jobs/{job.id}/applicants/{p1}/hire", headers=headers)
    assert again.status_code == 200 and again.json()["notified"] == 0
    assert _notifications(pg_db, first) == ["hired"]
    assert pg_client.post(f"/client/jobs/{job.id}/applicants/{p2}/hire", headers=headers).status_code == 409


def test_unverified_applicant_cannot_be_hired(pg_client, pg_db):
    client = _user(pg_db, client=True)
    worker = _user(pg_db, worker=True, verified=False)
    job = _job(pg_db, client)
    proposal = _apply(pg_db, job, worker)
    response = pg_client.post(f"/client/jobs/{job.id}/applicants/{proposal}/hire", headers=_auth(client))
    assert response.status_code == 409
    assert _notifications(pg_db, worker) == []


def test_unfunded_job_explains_what_to_do(pg_client, pg_db):
    client = _user(pg_db, client=True)
    job = _job(pg_db, client, funded=False)
    body = pg_client.get(f"/client/jobs/{job.id}/applicants", headers=_auth(client)).json()
    assert body["can_hire"] is False
    assert "Fund this job" in body["hiring_closed_reason"]


def test_summary_needs_a_verified_login(pg_client, pg_db):
    assert pg_client.get("/client/summary").status_code == 401
    unverified = _user(pg_db, client=True, verified=False)
    assert pg_client.get("/client/summary", headers=_auth(unverified)).status_code == 403


def test_summary_counts_proposals_escrow_spending_and_activity(pg_client, pg_db):
    client = _user(pg_db, client=True)
    open_job = _job(pg_db, client)
    hired_job = _job(pg_db, client)
    _job(pg_db, client, funded=False)  # posted, not paid yet: not active, nothing in escrow
    _job(pg_db, _user(pg_db, client=True))  # someone else's job is never counted
    for _ in range(2):
        _apply(pg_db, open_job, _user(pg_db, worker=True))
    nusrat = _user(pg_db, "Nusrat Jahan", worker=True)
    proposal = _apply(pg_db, hired_job, nusrat, price_taka=2800)
    assert pg_client.post(f"/client/jobs/{hired_job.id}/applicants/{proposal}/hire",
                          headers=_auth(client)).status_code == 200
    finished = (None, None, "Old poster", "Design", 1000, 20, True, (5, "Great", []), (5, "Nice", []))
    assert _finished_task(pg_db, client.id, _user(pg_db, worker=True).id, finished, NOW)

    body = pg_client.get("/client/summary", headers=_auth(client)).json()
    assert body["active_projects"] == 2
    assert body["funded_projects"] == 1 and body["in_progress_projects"] == 1
    assert body["tasks_posted"] == 4 and body["tasks_completed"] == 1
    assert body["new_proposals"] == 2
    assert body["busiest_job"]["job_id"] == str(open_job.id)
    assert body["in_escrow_taka"] == 3000 + 2800  # the cheaper bid's difference went back to the client
    assert {j["job_id"] for j in body["escrow_jobs"]} == {str(open_job.id), str(hired_job.id)}
    assert body["spent_taka"] == 1000
    texts = [a["text"] for a in body["activity"]]
    assert f"You hired Nusrat for {hired_job.title}" in texts
    assert any(t.endswith("escrow funded") for t in texts)
