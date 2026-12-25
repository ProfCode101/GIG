"""Job chat after acceptance, reporting a chat to the admins, and admins hiding a message (real PostgreSQL)."""

import secrets
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.security import create_access_token
from app.modules.chat import service as chat
from app.modules.payments import escrow, service as payments
from app.modules.users.models import StaffRole, User
from tests.payments.test_escrow import funded  # noqa: F401  (a funded job with one application)


def _auth(user) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def chatting(funded):  # noqa: F811
    """A hired job with a few messages: the chat opens when the client accepts the worker."""
    db, client, worker, outsider, job, proposal = funded
    escrow.hire(db, client.id, job.id, proposal.id)
    ids = {}
    for key, sender, body in (
        ("hello", client, "Hi! When can you come?"),
        ("rude", worker, "Pay me double or I will leave a fake review. Send cash to my bkash."),
        ("reply", client, "That is not okay."),
    ):
        ids[key] = chat.send(db, job.id, sender.id, uuid4(), body)
    admin = User(full_name="Chat Admin", email=f"admin-{secrets.token_hex(4)}@admin.gig.com",
                 mobile_e164=f"+88017{secrets.randbelow(10**8):08d}", status="active",
                 verification_status="verified", verified_at=payments.now())
    db.add(admin); db.flush()
    db.add(StaffRole(user_id=admin.id, role="admin")); db.commit()
    return db, client, worker, outsider, job, admin, ids


def test_chat_opens_after_acceptance_and_both_sides_see_messages(pg_client, funded):  # noqa: F811
    db, client, worker, outsider, job, proposal = funded
    assert pg_client.get(f"/chat/jobs/{job.id}", headers=_auth(client)).status_code == 404  # nobody hired yet

    escrow.hire(db, client.id, job.id, proposal.id)
    chat.send(db, job.id, client.id, uuid4(), "Hello, thanks for applying!")
    chat.send(db, job.id, worker.id, uuid4(), "Happy to help.")

    for user in (client, worker):
        reply = pg_client.get(f"/chat/jobs/{job.id}", headers=_auth(user)).json()
        assert [m["body"] for m in reply["messages"]] == ["Hello, thanks for applying!", "Happy to help."]
        assert reply["writable"] is True
    assert pg_client.get(f"/chat/jobs/{job.id}", headers=_auth(outsider)).status_code == 404


def test_member_reports_a_message_and_admin_sees_it_in_the_queue(pg_client, chatting):
    db, client, worker, _, job, admin, ids = chatting
    reply = pg_client.post(
        f"/chat/jobs/{job.id}/report",
        json={"reason": "scam", "details": "Asked for extra money outside GIG and threatened a fake review.",
              "message_id": ids["rude"]},
        headers=_auth(client),
    )
    assert reply.status_code == 201, reply.text

    queue = pg_client.get("/admin/reports", headers=_auth(admin)).json()
    item = next(i for i in queue["items"] if i["id"] == reply.json()["id"])
    assert item["source"] == "chat" and item["reported"]["user_id"] == str(worker.id)
    assert item["message"]["body"].startswith("Pay me double") and item["message"]["hidden"] is False
    assert item["job_id"] == str(job.id)

    # The reporter gets "Report received" in their bell.
    titles = [n["title"] for n in pg_client.get("/notifications", headers=_auth(client)).json()["items"]]
    assert "Report received" in titles


def test_whole_conversation_can_be_reported_by_either_side(pg_client, chatting):
    _, client, worker, _, job, admin, _ = chatting
    reply = pg_client.post(f"/chat/jobs/{job.id}/report",
                           json={"reason": "harassment", "details": "The client keeps messaging me at night."},
                           headers=_auth(worker))
    assert reply.status_code == 201
    item = next(i for i in pg_client.get("/admin/reports", headers=_auth(admin)).json()["items"]
                if i["id"] == reply.json()["id"])
    assert item["reported"]["user_id"] == str(client.id) and item["message"] is None


def test_report_rules(pg_client, chatting):
    _, client, worker, outsider, job, _, ids = chatting
    body = {"reason": "other", "details": "Something is wrong here, please check."}
    # Not my own message, not outside the chat, not a stranger.
    assert pg_client.post(f"/chat/jobs/{job.id}/report", json={**body, "message_id": ids["hello"]},
                          headers=_auth(client)).status_code == 400
    assert pg_client.post(f"/chat/jobs/{job.id}/report", json={**body, "message_id": str(uuid4())},
                          headers=_auth(client)).status_code == 404
    assert pg_client.post(f"/chat/jobs/{job.id}/report", json=body, headers=_auth(outsider)).status_code == 404
    assert pg_client.post(f"/chat/jobs/{job.id}/report", json={**body, "details": "short"},
                          headers=_auth(client)).status_code == 422
    # One open report per person about the same member.
    assert pg_client.post(f"/chat/jobs/{job.id}/report", json=body, headers=_auth(client)).status_code == 201
    again = pg_client.post(f"/chat/jobs/{job.id}/report", json=body, headers=_auth(client))
    assert again.status_code == 409 and "already" in again.json()["detail"]


def test_admin_reads_transcript_and_hides_the_message(pg_client, chatting):
    db, client, worker, _, job, admin, ids = chatting
    report_id = pg_client.post(
        f"/chat/jobs/{job.id}/report",
        json={"reason": "scam", "details": "Asked for money outside the app.", "message_id": ids["rude"]},
        headers=_auth(client),
    ).json()["id"]

    transcript = pg_client.get(f"/chat/admin/reports/{report_id}/transcript", headers=_auth(admin)).json()
    assert transcript["reported_message_id"] == ids["rude"]
    assert [m["body"][:10] for m in transcript["messages"]] == ["Hi! When c", "Pay me dou", "That is no"]
    rude = next(m for m in transcript["messages"] if m["id"] == ids["rude"])
    assert rude["is_reported_member"] is True and rude["sender_name"].endswith("(worker)")

    hidden = pg_client.post(f"/chat/admin/reports/{report_id}/messages/{ids['rude']}/hide",
                            json={"reason": "Off-platform payment request"}, headers=_auth(admin))
    assert hidden.status_code == 200
    assert next(m for m in hidden.json()["messages"] if m["id"] == ids["rude"])["hidden"] is True

    # Both people now see it as hidden; the admin still sees the original text.
    for user in (client, worker):
        bodies = [m["body"] for m in pg_client.get(f"/chat/jobs/{job.id}", headers=_auth(user)).json()["messages"]]
        assert "[Message hidden]" in bodies and not any(b.startswith("Pay me double") for b in bodies)
    again = pg_client.get(f"/chat/admin/reports/{report_id}/transcript", headers=_auth(admin)).json()
    assert next(m for m in again["messages"] if m["id"] == ids["rude"])["body"].startswith("Pay me double")
    queue_item = next(i for i in pg_client.get("/admin/reports", headers=_auth(admin)).json()["items"] if i["id"] == report_id)
    assert queue_item["message"]["hidden"] is True
    assert db.scalar(text("select count(*) from gig.audit_log where action = 'chat_message.hidden'")) >= 1


def test_only_admins_can_moderate(pg_client, chatting):
    _, client, worker, _, job, _, ids = chatting
    report_id = pg_client.post(f"/chat/jobs/{job.id}/report",
                               json={"reason": "other", "details": "Please look at this conversation."},
                               headers=_auth(client)).json()["id"]
    assert pg_client.get(f"/chat/admin/reports/{report_id}/transcript", headers=_auth(client)).status_code == 403
    assert pg_client.post(f"/chat/admin/reports/{report_id}/messages/{ids['rude']}/hide",
                          json={"reason": "nope"}, headers=_auth(worker)).status_code == 403
