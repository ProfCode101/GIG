"""Public profiles: who may look, what is shown, and what stays private.

Runs against the real PostgreSQL database (pg_client); every test is rolled back.
"""

import secrets
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import text

from app.core.security import create_access_token
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.public_profiles.seed_demo_history import _finished_task
from app.modules.users.models import StaffRole, User

NOW = datetime.now(timezone.utc)


def _user(db, name="Test Member", *, worker=False, client=False, verified=True, admin=False) -> User:
    user = User(
        full_name=name,
        email=f"member-{secrets.token_hex(6)}@{'admin.gig.com' if admin else 'example.com'}",
        mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
        status="active",
        email_verified_at=NOW,
        verification_status="verified" if verified else "not_submitted",
        verified_at=NOW if verified else None,
    )
    db.add(user)
    db.flush()
    if worker:
        db.add(GigWorkerProfile(user_id=user.id, bio="I fix things."))
    if client:
        db.add(ClientProfile(user_id=user.id))
    if admin:
        db.add(StaffRole(user_id=user.id, role="admin"))
    db.flush()
    return user


def _auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _task(db, client: User, worker: User, *, title=None, price=2000, on_time=True,
          client_says=(5, "Great work", ["on_time"]), worker_says=(4, "Clear brief", ["clear_instructions"])):
    task = (None, None, title or f"Task {secrets.token_hex(3)}", "Design", price, 10, on_time, client_says, worker_says)
    assert _finished_task(db, client.id, worker.id, task, NOW)


def test_profiles_need_a_login(pg_client):
    assert pg_client.get(f"/public-profiles/{uuid4()}").status_code == 401


def test_unverified_members_cannot_look(pg_client, pg_db):
    viewer = _user(pg_db, worker=True, verified=False)
    worker = _user(pg_db, worker=True)
    assert pg_client.get(f"/public-profiles/{worker.id}", headers=_auth(viewer)).status_code == 403


def test_admins_can_look(pg_client, pg_db):
    admin = _user(pg_db, admin=True, verified=False)
    worker = _user(pg_db, worker=True)
    assert pg_client.get(f"/public-profiles/{worker.id}", headers=_auth(admin)).status_code == 200


def test_new_worker_has_an_empty_but_valid_profile(pg_client, pg_db):
    viewer = _user(pg_db, client=True)
    worker = _user(pg_db, "Nadia Rahman", worker=True)
    body = pg_client.get(f"/public-profiles/{worker.id}", headers=_auth(viewer)).json()
    assert body["full_name"] == "Nadia Rahman"
    assert body["role"] == "worker"
    assert body["bio"] == "I fix things."
    assert body["rating"] == {"average": None, "count": 0, "stars": {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}}
    assert body["completed_total"] == 0
    assert body["reviews"]["items"] == []
    assert body["is_me"] is False
    # nothing private
    assert "email" not in body and "mobile" not in body


def test_worker_profile_shows_ratings_reviews_and_history(pg_client, pg_db):
    client = _user(pg_db, "Sadia Karim", client=True)
    other_client = _user(pg_db, "Rahim Uddin", client=True)
    worker = _user(pg_db, "Tanvir Ahmed", worker=True)
    _task(pg_db, client, worker, title="Logo", price=2500)
    _task(pg_db, client, worker, title="Flyer", price=1200, client_says=(4, "Good", ["skilled"]))
    _task(pg_db, other_client, worker, title="Sign", price=3000, on_time=False, client_says=(3, None, []))

    body = pg_client.get(f"/public-profiles/{worker.id}", headers=_auth(client)).json()
    assert body["rating"]["average"] == 4.0
    assert body["rating"]["count"] == 3
    assert body["rating"]["stars"] == {"5": 1, "4": 1, "3": 1, "2": 0, "1": 0}
    assert body["completed_total"] == 3
    assert {t["title"] for t in body["completed_tasks"]} == {"Logo", "Flyer", "Sign"}
    stats = {s["label"]: s["value"] for s in body["stats"]}
    assert stats["Completed tasks"] == "3"
    assert stats["On-time delivery"] == "67%"
    assert stats["Repeat clients"] == "50%"  # Sadia came back, Rahim did not
    assert stats["Starting price"] == "৳ 1,200"
    names = {r["reviewer_name"] for r in body["reviews"]["items"]}
    assert names == {"Sadia K.", "Rahim U."}  # never the full name
    assert "On time" in next(r for r in body["reviews"]["items"] if r["job_title"] == "Logo")["tags"]


def test_client_side_shows_what_workers_said(pg_client, pg_db):
    client = _user(pg_db, "Sadia Karim", client=True, worker=True)
    worker = _user(pg_db, "Tanvir Ahmed", worker=True)
    _task(pg_db, client, worker, title="Logo", worker_says=(5, "Paid on time", ["paid_promptly"]))

    as_worker = pg_client.get(f"/public-profiles/{client.id}", headers=_auth(worker)).json()
    assert as_worker["role"] == "worker" and as_worker["roles"] == ["worker", "client"]
    assert as_worker["rating"]["count"] == 0  # nobody reviewed her work as a worker

    body = pg_client.get(f"/public-profiles/{client.id}?role=client", headers=_auth(worker)).json()
    assert body["role"] == "client"
    assert body["rating"]["average"] == 5.0
    assert body["reviews"]["items"][0]["comment"] == "Paid on time"
    assert body["reviews"]["items"][0]["reviewer_name"] == "Tanvir A."
    stats = {s["label"]: s["value"] for s in body["stats"]}
    assert stats["Tasks completed"] == "1"
    assert body["skills"] == [] and body["portfolio"] == []


def test_hidden_and_not_yet_visible_reviews_are_left_out(pg_client, pg_db):
    client = _user(pg_db, client=True)
    worker = _user(pg_db, worker=True)
    admin = _user(pg_db, admin=True)
    _task(pg_db, client, worker, title="Hidden")
    _task(pg_db, client, worker, title="Waiting")
    pg_db.execute(text("""update gig.reviews set hidden_at = now(), hidden_by = :admin, hidden_reason = 'abuse'
                          where job_id = (select id from gig.jobs where title = 'Hidden' and client_user_id = :c)
                            and reviewer_role = 'client'"""), {"admin": admin.id, "c": client.id})
    pg_db.execute(text("""update gig.reviews set visible_at = null
                          where job_id = (select id from gig.jobs where title = 'Waiting' and client_user_id = :c)
                            and reviewer_role = 'client'"""), {"c": client.id})
    pg_db.flush()
    body = pg_client.get(f"/public-profiles/{worker.id}", headers=_auth(client)).json()
    assert body["rating"]["count"] == 0
    assert body["reviews"]["total"] == 0
    assert body["completed_total"] == 2  # the tasks still count as done


def test_reviews_page_by_page(pg_client, pg_db):
    client = _user(pg_db, client=True)
    worker = _user(pg_db, worker=True)
    for _ in range(7):
        _task(pg_db, client, worker)
    headers = _auth(client)
    first = pg_client.get(f"/public-profiles/{worker.id}", headers=headers).json()["reviews"]
    assert first["total"] == 7 and len(first["items"]) == 5
    rest = pg_client.get(f"/public-profiles/{worker.id}/reviews?role=worker&offset=5", headers=headers).json()
    assert len(rest["items"]) == 2


def test_missing_admin_and_deactivated_profiles_are_404(pg_client, pg_db):
    viewer = _user(pg_db, client=True)
    headers = _auth(viewer)
    admin = _user(pg_db, admin=True, worker=True)
    gone = _user(pg_db, worker=True)
    gone.status = "deactivated"
    pg_db.flush()
    client_only = _user(pg_db, client=True)
    assert pg_client.get(f"/public-profiles/{uuid4()}", headers=headers).status_code == 404
    assert pg_client.get(f"/public-profiles/{admin.id}", headers=headers).status_code == 404
    assert pg_client.get(f"/public-profiles/{gone.id}", headers=headers).status_code == 404
    assert pg_client.get(f"/public-profiles/{client_only.id}?role=worker", headers=headers).status_code == 404


def test_my_own_profile_is_marked(pg_client, pg_db):
    me = _user(pg_db, worker=True)
    assert pg_client.get(f"/public-profiles/{me.id}", headers=_auth(me)).json()["is_me"] is True
