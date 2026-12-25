"""Reviews after a finished task: both sides rate each other, double-blind (real PostgreSQL)."""

import pytest
from sqlalchemy import text

from app.core.security import create_access_token
from app.modules.payments import escrow
from app.modules.reviews.visibility import publish_due_reviews
from tests.payments.test_escrow import funded  # noqa: F401  (a funded job with one application)


def _auth(user) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def released(funded):  # noqa: F811
    """A task whose work was approved and paid: the moment reviews open."""
    db, client, worker, outsider, job, proposal = funded
    escrow.hire(db, client.id, job.id, proposal.id)
    escrow.start(db, worker.id, job.id)
    escrow.complete(db, worker.id, job.id, "Finished the requested work")
    escrow.approve(db, client.id, job.id)
    return db, client, worker, outsider, job


def _review(pg_client, user, job, rating, comment=None, tags=()):
    return pg_client.post(
        "/reviews",
        json={"job_id": str(job.id), "rating": rating, "comment": comment, "tags": list(tags)},
        headers=_auth(user),
    )


def test_reviews_open_only_after_payment_release(pg_client, funded):  # noqa: F811
    db, client, worker, _, job, proposal = funded
    escrow.hire(db, client.id, job.id, proposal.id)
    reply = _review(pg_client, client, job, 5)
    assert reply.status_code == 409
    state = pg_client.get(f"/reviews/jobs/{job.id}", headers=_auth(client)).json()
    assert state["can_review"] is False and "released" in state["reason"]


def test_both_sides_review_and_reviews_appear_on_public_profiles(pg_client, released):
    db, client, worker, _, job = released
    assert pg_client.get(f"/reviews/jobs/{job.id}", headers=_auth(client)).json()["can_review"] is True

    # 1. The client reviews the worker: saved, but hidden until the worker reviews too.
    mine = _review(pg_client, client, job, 5, "Quick, tidy and friendly work.", ["on_time", "skilled"])
    assert mine.status_code == 201, mine.text
    assert mine.json()["is_visible"] is False

    worker_view = pg_client.get(f"/reviews/jobs/{job.id}", headers=_auth(worker)).json()
    assert worker_view["they_reviewed"] is True and worker_view["their_review"] is None
    profile = pg_client.get(f"/public-profiles/{worker.id}", params={"role": "worker"}, headers=_auth(client)).json()
    assert profile["rating"]["count"] == 0  # nothing public yet

    # 2. The worker reviews the client: both reviews become public at once.
    theirs = _review(pg_client, worker, job, 4, "Clear instructions and paid promptly.", ["clear_instructions"])
    assert theirs.status_code == 201 and theirs.json()["is_visible"] is True

    worker_profile = pg_client.get(f"/public-profiles/{worker.id}", params={"role": "worker"}, headers=_auth(client)).json()
    assert worker_profile["rating"]["count"] == 1 and worker_profile["rating"]["average"] == 5
    assert worker_profile["reviews"]["items"][0]["comment"] == "Quick, tidy and friendly work."
    assert set(worker_profile["reviews"]["items"][0]["tags"]) == {"On time", "Skilled"}

    client_profile = pg_client.get(f"/public-profiles/{client.id}", params={"role": "client"}, headers=_auth(worker)).json()
    assert client_profile["rating"]["count"] == 1 and client_profile["rating"]["average"] == 4
    assert client_profile["reviews"]["items"][0]["comment"] == "Clear instructions and paid promptly."

    # The stored star counts (used by the reviews API) moved with them.
    assert db.execute(text("select rating_count, rating_avg from gig.gig_worker_profiles where user_id = :u"),
                      {"u": worker.id}).one() == (1, 5)
    summary = pg_client.get(f"/reviews/users/{client.id}", params={"role": "client"}, headers=_auth(worker)).json()
    assert summary["summary"]["rating_count"] == 1 and summary["summary"]["distribution"]["4"] == 1

    # Each side now sees the other's review on the task.
    state = pg_client.get(f"/reviews/jobs/{job.id}", headers=_auth(client)).json()
    assert state["can_review"] is False and state["their_review"]["rating"] == 4


def test_each_side_reviews_once(pg_client, released):
    _, client, _, _, job = released
    assert _review(pg_client, client, job, 5).status_code == 201
    again = _review(pg_client, client, job, 1)
    assert again.status_code == 409 and "already reviewed" in again.json()["detail"]


def test_only_the_client_and_hired_worker_can_review(pg_client, released):
    _, _, _, outsider, job = released
    reply = _review(pg_client, outsider, job, 1, "I was never part of this.")
    assert reply.status_code in (403, 404)


def test_contact_details_and_wrong_tags_are_refused(pg_client, released):
    _, client, worker, _, job = released
    assert _review(pg_client, client, job, 5, "Call me on 01712345678").status_code == 422
    # "clear_instructions" is a tag for clients, so a client can't give it to a worker.
    assert _review(pg_client, client, job, 5, tags=["clear_instructions"]).status_code == 422
    assert _review(pg_client, worker, job, 0).status_code == 422  # ratings are 1 to 5


def test_lone_review_is_published_when_the_window_ends(pg_client, released):
    db, client, worker, _, job = released
    _review(pg_client, client, job, 3, "Okay overall.")
    db.execute(text("update gig.jobs set status_changed_at = now() - interval '15 days' where id = :j"), {"j": job.id})
    db.commit()

    @__import__("contextlib").contextmanager
    def same_session():
        yield db

    assert publish_due_reviews(same_session) == 1
    profile = pg_client.get(f"/public-profiles/{worker.id}", params={"role": "worker"}, headers=_auth(client)).json()
    assert profile["rating"]["count"] == 1
    late = pg_client.get(f"/reviews/jobs/{job.id}", headers=_auth(worker)).json()
    assert late["can_review"] is False and "ended" in late["reason"]


def test_reviewee_is_notified(pg_client, released):
    db, client, worker, _, job = released
    _review(pg_client, client, job, 5)
    titles = [i["title"] for i in pg_client.get("/notifications", headers=_auth(worker)).json()["items"]]
    assert "New review" in titles
