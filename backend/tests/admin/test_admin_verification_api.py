"""Admin verification review: access rules, the queue, approve, reject, and the posting gate.

Runs against the real PostgreSQL database (pg_client); every test is rolled back.
"""

import io
import secrets
from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from PIL import Image

from app.core.security import create_access_token
from app.modules.users.models import StaffRole, User
from app.modules.verification import review, service
from app.modules.verification.schema import ConfirmNidInput


def _user(db, name="Test Member", *, admin=False, domain=None) -> User:
    domain = domain or ("admin.gig.com" if admin else "example.com")
    user = User(
        full_name=name,
        email=f"member-{secrets.token_hex(6)}@{domain}",
        mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
        status="active",
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    if admin:
        db.add(StaffRole(user_id=user.id, role="admin"))
        db.flush()
    return user


def _auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _image(color) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(output, format="PNG")
    return output.getvalue()


def _submit_documents(db, user: User) -> None:
    """What the NID upload + face check + movement check do, without the camera."""
    submission_id = uuid4()
    service.save_confirmed_nid(db, user.id, ConfirmNidInput(
        submission_id=submission_id, nid_number="1234567890", full_name=user.full_name,
        date_of_birth=date(1999, 1, 1),
    ))
    review.stage_document(user.id, submission_id, _image("navy"))
    review.stage_selfie(user.id, submission_id, _image("tan"), True, 0.81)
    review.submit_for_review(db, user.id, submission_id)


@pytest.fixture
def admin(pg_db):
    return _user(pg_db, "Admin Person", admin=True)


def test_admin_routes_need_a_login(pg_client):
    assert pg_client.get("/admin/verifications").status_code == 401
    assert pg_client.get("/admin/me").status_code == 401


def test_non_admin_gets_403(pg_client, pg_db):
    member = _user(pg_db)
    headers = _auth(member)
    assert pg_client.get("/admin/verifications", headers=headers).status_code == 403
    assert pg_client.get(f"/admin/verifications/{member.id}", headers=headers).status_code == 403
    assert pg_client.post(f"/admin/verifications/{member.id}/approve", headers=headers).status_code == 403


def test_admin_role_needs_an_admin_email(pg_client, pg_db):
    staff_with_normal_email = _user(pg_db, admin=True, domain="example.com")
    headers = _auth(staff_with_normal_email)
    assert pg_client.get("/admin/verifications", headers=headers).status_code == 403
    assert pg_client.get("/admin/me", headers=headers).json()["is_admin"] is False


def test_nobody_can_register_an_admin_email(pg_client):
    response = pg_client.post("/auth/register", json={
        "full_name": "Sneaky Person", "email": "sneaky@admin.gig.com",
        "phone": f"017{secrets.randbelow(10**8):08d}", "password": "test-password-123", "role": "client",
    })
    assert response.status_code == 409
    assert "/auth/admin-register" in response.json()["detail"]


def _admin_signup(pg_client, **changes):
    body = {"full_name": "New Admin", "email": f"new-{secrets.token_hex(4)}@admin.gig.com",
            "password": "My-own-password-1", "admin_code": "team-code"}
    return pg_client.post("/admin/register", json={**body, **changes})


def test_admin_sign_up_needs_the_team_code(pg_client, monkeypatch):
    monkeypatch.delenv("ADMIN_SIGNUP_CODE", raising=False)
    assert _admin_signup(pg_client).status_code == 403  # turned off without a code on the server

    monkeypatch.setenv("ADMIN_SIGNUP_CODE", "team-code")
    assert _admin_signup(pg_client, admin_code="wrong").status_code == 403
    assert _admin_signup(pg_client, email="someone@example.com").status_code == 422


def test_any_admin_email_with_own_password_gets_the_admin_panel(pg_client, monkeypatch):
    monkeypatch.setenv("ADMIN_SIGNUP_CODE", "team-code")
    email = f"rabeya-{secrets.token_hex(4)}@admin.gig.com"
    assert _admin_signup(pg_client, email=email).status_code == 201
    assert _admin_signup(pg_client, email=email).status_code == 409  # only once

    login = pg_client.post("/auth/login", json={"email": email, "password": "My-own-password-1"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert pg_client.get("/admin/me", headers=headers).json()["is_admin"] is True
    assert pg_client.get("/admin/verifications", headers=headers).status_code == 200


def test_me_tells_admins_and_members_apart(pg_client, pg_db, admin):
    member = _user(pg_db)
    mine = pg_client.get("/admin/me", headers=_auth(member)).json()
    assert mine == {"is_admin": False, "verification_status": "not_submitted", "latest_request": None}
    assert pg_client.get("/admin/me", headers=_auth(admin)).json()["is_admin"] is True


def test_new_member_shows_up_before_and_after_submitting(pg_client, pg_db, admin):
    member = _user(pg_db, "Queue Person")
    headers = _auth(admin)

    waiting = pg_client.get("/admin/verifications", params={"status": "not_submitted", "q": "Queue Person"}, headers=headers)
    assert waiting.status_code == 200
    assert [item["user_id"] for item in waiting.json()["items"]] == [str(member.id)]
    # no documents yet: cannot be approved
    assert pg_client.post(f"/admin/verifications/{member.id}/approve", headers=headers).status_code == 409

    _submit_documents(pg_db, member)
    pending = pg_client.get("/admin/verifications", params={"q": "Queue Person"}, headers=headers).json()
    assert pending["items"][0]["verification_status"] == "pending"
    assert pending["items"][0]["face_match_result"] == "match"
    assert pending["counts"]["pending"] >= 1

    detail = pg_client.get(f"/admin/verifications/{member.id}", headers=headers).json()
    assert detail["can_decide"] is True
    assert detail["document_image"].startswith("data:image/jpeg;base64,")
    assert detail["selfie_image"].startswith("data:image/jpeg;base64,")
    assert detail["nid"]["nid_number"] == "1234567890"


def test_approve_makes_the_member_verified(pg_client, pg_db, admin):
    member = _user(pg_db)
    _submit_documents(pg_db, member)

    response = pg_client.post(f"/admin/verifications/{member.id}/approve", headers=_auth(admin))
    assert response.status_code == 200, response.text
    assert response.json()["verification_status"] == "verified"
    pg_db.refresh(member)
    assert member.verification_status == "verified" and member.verified_at is not None
    assert pg_client.get("/admin/me", headers=_auth(member)).json()["verification_status"] == "verified"
    # already decided
    assert pg_client.post(f"/admin/verifications/{member.id}/approve", headers=_auth(admin)).status_code == 409


def test_reject_needs_a_reason_and_the_member_sees_it(pg_client, pg_db, admin):
    member = _user(pg_db)
    _submit_documents(pg_db, member)
    url = f"/admin/verifications/{member.id}/reject"

    assert pg_client.post(url, json={}, headers=_auth(admin)).status_code == 422
    assert pg_client.post(url, json={"reason_code": "other"}, headers=_auth(admin)).status_code == 422

    response = pg_client.post(url, json={"reason_code": "blurry_document", "note": "Too dark"}, headers=_auth(admin))
    assert response.status_code == 200, response.text
    latest = pg_client.get("/admin/me", headers=_auth(member)).json()
    assert latest["verification_status"] == "rejected"
    assert latest["latest_request"]["rejection_reason_code"] == "blurry_document"
    assert latest["latest_request"]["rejection_note"] == "Too dark"

    # they can submit again, and land back in the queue
    _submit_documents(pg_db, member)
    pg_db.refresh(member)
    assert member.verification_status == "pending"


def test_admins_are_not_in_the_queue(pg_client, pg_db, admin):
    response = pg_client.get(f"/admin/verifications/{admin.id}", headers=_auth(admin))
    assert response.status_code == 404


def test_only_verified_members_can_post_tasks(pg_client, pg_db):
    member = _user(pg_db)
    response = pg_client.post("/jobs", json={}, headers=_auth(member))
    assert response.status_code == 403
    assert "verified by an admin" in response.json()["detail"]
