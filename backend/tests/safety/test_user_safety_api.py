"""Feature 3: blocking, reporting, activity history and admin suspensions.

Runs against the real PostgreSQL database (pg_client); every test is rolled back.
Every account is new, so nothing depends on the demo data.
"""

import secrets
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, hash_password
from app.modules.applicants.seed_demo_applicants import _fund
from app.modules.jobs.models import Job
from app.modules.payments import escrow
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import StaffRole, User

NOW = datetime.now(timezone.utc)
PASSWORD = "Safety-test-password-1"


def _user(db, name="Test Member", *, worker=False, client=False, admin=False) -> User:
    user = User(
        full_name=name,
        email=f"member-{secrets.token_hex(6)}@{'admin.gig.com' if admin else 'example.com'}",
        mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
        password_hash=hash_password(PASSWORD),
        status="active",
        email_verified_at=NOW,
        verification_status="verified",
        verified_at=NOW,
    )
    db.add(user)
    db.flush()
    if worker:
        db.add(GigWorkerProfile(user_id=user.id))
    if client:
        db.add(ClientProfile(user_id=user.id))
    if admin:
        db.add(StaffRole(user_id=user.id, role="admin"))
    db.flush()
    return user


def _auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _job(db, client: User) -> Job:
    escrow.actor(db, "client", client.id)
    job = Job(client_user_id=client.id, title=f"Poster {secrets.token_hex(3)}", description="Design a poster",
              budget_poisha=300000, category_id=db.execute(text("select min(id) from gig.categories")).scalar_one(),
              duration_value=1, duration_unit="weeks", deadline_at=NOW + timedelta(days=5),
              hire_by_at=NOW + timedelta(days=7), unpaid_expires_at=NOW + timedelta(days=1), is_remote=True,
              moderation_status="good")
    db.add(job)
    db.flush()
    _fund(db, job, client, NOW)
    return job


def _apply(client, job: Job, worker: User):
    return client.post(f"/worker/tasks/{job.id}/apply", headers=_auth(worker),
                       json={"message": "I can design this poster for you."})


# ---------- logins and roles ----------


def test_everything_needs_a_login(pg_client):
    some_id = "00000000-0000-0000-0000-000000000001"
    assert pg_client.get("/activity").status_code == 401
    assert pg_client.post(f"/safety/blocks/{some_id}").status_code == 401
    assert pg_client.post("/safety/reports", json={}).status_code == 401
    assert pg_client.get("/admin/reports").status_code == 401
    assert pg_client.post(f"/admin/users/{some_id}/suspend", json={"reason": "spam"}).status_code == 401


def test_admin_pages_are_admin_only(pg_client, pg_db):
    member, other = _user(pg_db, worker=True), _user(pg_db)
    headers = _auth(member)
    assert pg_client.get("/admin/reports", headers=headers).status_code == 403
    assert pg_client.get("/admin/users", headers=headers).status_code == 403
    assert pg_client.post(f"/admin/users/{other.id}/suspend", headers=headers,
                          json={"reason": "Spamming people"}).status_code == 403


# ---------- blocking ----------


def test_blocked_worker_cant_apply_and_is_hidden_from_the_client(pg_client, pg_db):
    client, worker, other = _user(pg_db, client=True), _user(pg_db, worker=True), _user(pg_db, worker=True)
    job = _job(pg_db, client)
    assert _apply(pg_client, job, worker).status_code == 201
    assert _apply(pg_client, job, other).status_code == 201

    blocked = pg_client.post(f"/safety/blocks/{worker.id}", headers=_auth(client))
    assert blocked.status_code == 200, blocked.text
    assert blocked.json()["blocked_by_me"] is True
    assert pg_client.get(f"/safety/users/{client.id}", headers=_auth(worker)).json()["blocked_me"] is True

    applicants = pg_client.get(f"/client/jobs/{job.id}/applicants", headers=_auth(client)).json()["applicants"]
    assert [a["worker_id"] for a in applicants] == [str(other.id)]  # the blocked worker is hidden

    second_job = _job(pg_db, client)
    pg_db.commit()  # the refused apply rolls back; keep the setup (still undone after the test)
    refused = _apply(pg_client, second_job, worker)
    assert refused.status_code == 422  # the database rule, through the unchanged apply endpoint

    listed = pg_client.get("/safety/blocks", headers=_auth(client)).json()["items"]
    assert [b["user_id"] for b in listed] == [str(worker.id)]

    assert pg_client.post(f"/safety/blocks/{worker.id}/remove", headers=_auth(client)).json()["blocked_by_me"] is False
    assert _apply(pg_client, second_job, worker).status_code == 201


def test_blocking_works_both_ways_and_stops_hiring(pg_client, pg_db):
    client, worker = _user(pg_db, client=True), _user(pg_db, worker=True)
    job = _job(pg_db, client)
    proposal = _apply(pg_client, job, worker).json()["application_id"]
    pg_db.commit()  # the refused hires roll back; keep the setup (still undone after the test)
    # the WORKER blocks the client: the client can't hire them through either hire button
    assert pg_client.post(f"/safety/blocks/{client.id}", headers=_auth(worker)).status_code == 200
    mine = pg_client.post(f"/client/jobs/{job.id}/applicants/{proposal}/hire", headers=_auth(client))
    assert mine.status_code == 409
    # Nahian's escrow-page hire writes jobs.hired_worker_user_id too: the database rule stops it there as well
    with pytest.raises(IntegrityError, match="GIG_USER_BLOCKED"), pg_db.begin_nested():
        pg_db.execute(text("update gig.jobs set hired_worker_user_id = :w where id = :id"), {"w": worker.id, "id": job.id})
    assert pg_db.execute(text("select hired_worker_user_id from gig.jobs where id = :id"), {"id": job.id}).scalar() is None


def test_cant_block_yourself_or_staff(pg_client, pg_db):
    member, admin = _user(pg_db), _user(pg_db, admin=True)
    assert pg_client.post(f"/safety/blocks/{member.id}", headers=_auth(member)).status_code == 400
    assert pg_client.post(f"/safety/blocks/{admin.id}", headers=_auth(member)).status_code == 400


# ---------- reporting ----------


def test_report_a_member_once_and_the_admin_handles_it(pg_client, pg_db):
    reporter, reported, admin = _user(pg_db), _user(pg_db, worker=True), _user(pg_db, admin=True)
    body = {"reported_user_id": str(reported.id), "reason": "harassment",
            "details": "Sent me rude messages after I declined."}

    created = pg_client.post("/safety/reports", headers=_auth(reporter), json=body)
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "open"
    notified = pg_client.get("/notifications", headers=_auth(reporter)).json()["items"]
    assert [n["type"] for n in notified] == ["report_received"]  # shows in the reporter's notification bell
    assert pg_client.post("/safety/reports", headers=_auth(reporter), json=body).status_code == 409
    assert pg_client.get(f"/safety/users/{reported.id}", headers=_auth(reporter)).json()["open_report"] is True

    queue = pg_client.get("/admin/reports", headers=_auth(admin)).json()
    item = next(r for r in queue["items"] if r["id"] == created.json()["id"])
    assert item["reporter"]["user_id"] == str(reporter.id)
    assert item["reported"]["user_id"] == str(reported.id)

    decided = pg_client.post(f"/admin/reports/{item['id']}/decision", headers=_auth(admin),
                             json={"decision": "dismissed", "note": "Talked to both, no rule broken"})
    assert decided.status_code == 200, decided.text
    assert decided.json()["status"] == "dismissed"
    assert pg_client.post(f"/admin/reports/{item['id']}/decision", headers=_auth(admin),
                          json={"decision": "resolved", "note": "again"}).status_code == 409
    # closed, so the member may report again if it happens again
    assert pg_client.post("/safety/reports", headers=_auth(reporter), json=body).status_code == 201


def test_report_rules(pg_client, pg_db):
    member, other, stranger = _user(pg_db, client=True), _user(pg_db), _user(pg_db, client=True)
    base = {"reason": "scam", "details": "Asked me to pay outside GIG."}
    assert pg_client.post("/safety/reports", headers=_auth(member),
                          json={**base, "reported_user_id": str(member.id)}).status_code == 400
    assert pg_client.post("/safety/reports", headers=_auth(member),
                          json={**base, "reported_user_id": str(other.id), "details": "short"}).status_code == 422
    unrelated_job = _job(pg_db, stranger)
    assert pg_client.post("/safety/reports", headers=_auth(member),
                          json={**base, "reported_user_id": str(other.id), "job_id": str(unrelated_job.id)}).status_code == 400


# ---------- suspending ----------


def test_admin_suspends_and_reactivates_a_member(pg_client, pg_db):
    member, reporter, admin = _user(pg_db, worker=True), _user(pg_db), _user(pg_db, admin=True)
    report = pg_client.post("/safety/reports", headers=_auth(reporter), json={
        "reported_user_id": str(member.id), "reason": "scam", "details": "Asked me to pay outside GIG."}).json()
    token = _auth(member)
    assert pg_client.get("/activity", headers=token).status_code == 200

    suspended = pg_client.post(f"/admin/users/{member.id}/suspend", headers=_auth(admin),
                               json={"reason": "Asking members to pay outside GIG", "report_id": report["id"]})
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["account_status"] == "suspended"
    assert suspended.json()["suspension_reason"] == "Asking members to pay outside GIG"

    assert pg_client.get("/activity", headers=token).status_code == 401  # logged out at once
    login = pg_client.post("/auth/login", json={"email": member.email, "password": PASSWORD})
    assert login.status_code == 403
    assert "suspended by an admin: Asking members to pay outside GIG" in login.json()["detail"]

    closed = pg_client.get("/admin/reports?status=resolved", headers=_auth(admin)).json()["items"]
    assert report["id"] in {r["id"] for r in closed}  # suspending from a report resolves it
    actions = pg_db.execute(text("select action from gig.audit_log where target_id = :id"), {"id": member.id}).scalars().all()
    assert "account.suspended" in actions

    assert pg_client.post(f"/admin/users/{member.id}/suspend", headers=_auth(admin),
                          json={"reason": "again please"}).status_code == 409
    back = pg_client.post(f"/admin/users/{member.id}/reactivate", headers=_auth(admin))
    assert back.json()["account_status"] == "active"
    assert pg_client.post("/auth/login", json={"email": member.email, "password": PASSWORD}).status_code == 200


def test_admins_cant_be_suspended(pg_client, pg_db):
    admin, other_admin = _user(pg_db, admin=True), _user(pg_db, admin=True)
    body = {"reason": "Testing the rules"}
    assert pg_client.post(f"/admin/users/{admin.id}/suspend", headers=_auth(admin), json=body).status_code == 400
    assert pg_client.post(f"/admin/users/{other_admin.id}/suspend", headers=_auth(admin), json=body).status_code in (400, 404)

    # an account that hasn't confirmed its email yet can't be suspended, or reactivating would skip that step
    unconfirmed = _user(pg_db)
    unconfirmed.status = "pending_verification"
    pg_db.flush()
    assert pg_client.post(f"/admin/users/{unconfirmed.id}/suspend", headers=_auth(admin), json=body).status_code in (404, 409)


def test_admin_user_search(pg_client, pg_db):
    member, admin = _user(pg_db, "Findable Person"), _user(pg_db, admin=True)
    found = pg_client.get(f"/admin/users?q={member.email}", headers=_auth(admin)).json()
    assert [u["user_id"] for u in found["items"]] == [str(member.id)]


# ---------- activity history ----------


def test_activity_history_shows_both_roles_and_filters(pg_client, pg_db):
    client, worker = _user(pg_db, client=True, worker=True), _user(pg_db, worker=True)
    job = _job(pg_db, client)
    other_client = _user(pg_db, client=True)
    other_job = _job(pg_db, other_client)
    assert _apply(pg_client, other_job, client).status_code == 201  # the same person works too
    assert _apply(pg_client, job, worker).status_code == 201
    pg_client.post(f"/safety/blocks/{worker.id}", headers=_auth(client))

    page = pg_client.get("/activity", headers=_auth(client)).json()
    kinds = {item["kind"] for item in page["items"]}
    assert {"job_posted", "job_funded", "applied", "blocked", "joined"} <= kinds
    assert page["counts"]["client"] >= 1 and page["counts"]["worker"] == 1 and page["counts"]["safety"] == 1

    funded = next(i for i in page["items"] if i["kind"] == "job_funded")
    assert funded["amount_taka"] > 0 and funded["link"] == f"/payments/jobs/{job.id}/escrow"

    only_worker = pg_client.get("/activity?group=worker", headers=_auth(client)).json()
    assert {i["kind"] for i in only_worker["items"]} == {"applied"}
    assert only_worker["total"] == 1

    tomorrow = (NOW + timedelta(days=2)).date().isoformat()
    assert pg_client.get(f"/activity?from={tomorrow}", headers=_auth(client)).json()["total"] == 0
    # the other person's history doesn't include mine
    assert "job_posted" not in {i["kind"] for i in pg_client.get("/activity", headers=_auth(worker)).json()["items"]}
