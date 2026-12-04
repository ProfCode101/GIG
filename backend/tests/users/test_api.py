from datetime import datetime, timezone
from uuid import UUID, uuid4

import bcrypt
import pytest
from sqlalchemy.orm import Session

from app.modules.users.models import User


@pytest.fixture
def user_payload():
    return {
        "full_name": "Test User",
        "email": "test@example.com",
        "mobile_e164": "01712345678",
        "password": "test-password-only",
    }


@pytest.fixture
def created_user(client, user_payload):
    response = client.post("/users", json=user_payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_user_normalizes_contacts_and_hashes_password(client, test_engine, user_payload):
    response = client.post(
        "/users", json={**user_payload, "full_name": " Test User ", "email": " TEST@example.com "}
    )

    assert response.status_code == 201
    user = response.json()
    assert user["full_name"] == "Test User"
    assert user["email"] == "test@example.com"
    assert user["mobile_e164"] == "+8801712345678"
    assert user["status"] == "pending_verification"
    assert user["verification_status"] == "not_submitted"
    assert "password" not in user
    assert "password_hash" not in user
    with Session(test_engine) as db:
        stored_user = db.get(User, UUID(user["id"]))
        assert stored_user.password_updated_at is not None
        assert bcrypt.checkpw(user_payload["password"].encode(), stored_user.password_hash.encode())


@pytest.mark.parametrize(
    "changes",
    [
        {"full_name": " "},
        {"email": "invalid-email"},
        {"mobile_e164": "+12025550100"},
        {"password": "short"},
    ],
)
def test_create_user_rejects_invalid_payload(client, user_payload, changes):
    assert client.post("/users", json={**user_payload, **changes}).status_code == 422
    assert client.get("/users").json() == []


@pytest.mark.parametrize(
    "changes",
    [{"email": "TEST@example.com", "mobile_e164": "01812345678"}, {"email": "other@example.com"}],
)
def test_create_user_rejects_duplicate_contacts(client, user_payload, created_user, changes):
    response = client.post("/users", json={**user_payload, **changes})

    assert response.status_code == 409
    assert client.get("/users").json() == [created_user]


def test_list_users_supports_pagination(client, user_payload, created_user):
    response = client.post(
        "/users", json={**user_payload, "email": "other@example.com", "mobile_e164": "01812345678"}
    )
    assert response.status_code == 201
    expected = sorted([created_user, response.json()], key=lambda user: user["id"])

    first_page = client.get("/users", params={"limit": 1, "offset": 0})
    second_page = client.get("/users", params={"limit": 1, "offset": 1})

    assert first_page.status_code == second_page.status_code == 200
    assert first_page.json() == expected[:1]
    assert second_page.json() == expected[1:]
    assert client.get("/users", params={"limit": 0}).status_code == 422


def test_get_user_returns_created_record(client, created_user):
    response = client.get(f"/users/{created_user['id']}")

    assert response.status_code == 200
    assert response.json() == created_user
    assert client.get("/users/invalid-id").status_code == 422


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_user_returns_not_found(client, method):
    options = {"json": {"full_name": "Missing User"}} if method == "PATCH" else {}

    response = client.request(method, f"/users/{uuid4()}", **options)

    assert response.status_code == 404


def test_update_user_clears_verification_for_changed_contact(client, test_engine, created_user):
    with Session(test_engine) as db:
        user = db.get(User, UUID(created_user["id"]))
        user.email_verified_at = user.mobile_verified_at = datetime.now(timezone.utc)
        db.commit()

    path = f"/users/{created_user['id']}"
    response = client.patch(path, json={"full_name": "New Name", "mobile_e164": "01812345678"})

    assert response.status_code == 200
    updated = response.json()
    assert updated["full_name"] == "New Name"
    assert updated["mobile_e164"] == "+8801812345678"
    assert updated["mobile_verified_at"] is None
    assert updated["email_verified_at"] is not None
    assert client.get(path).json() == updated
    assert client.patch(path, json={"email": None}).status_code == 422

    changed_email = client.patch(path, json={"email": "NEW@example.com"})
    assert changed_email.status_code == 200
    assert changed_email.json()["email"] == "new@example.com"
    assert changed_email.json()["email_verified_at"] is None


def test_update_user_rolls_back_duplicate_contact(client, user_payload, created_user):
    other = client.post(
        "/users", json={**user_payload, "email": "other@example.com", "mobile_e164": "01812345678"}
    )
    assert other.status_code == 201
    path = f"/users/{created_user['id']}"

    response = client.patch(path, json={"email": "other@example.com", "full_name": "New Name"})

    assert response.status_code == 409
    assert client.get(path).json() == created_user


def test_delete_user_scrubs_record_and_frees_contacts(client, test_engine, user_payload, created_user):
    path = f"/users/{created_user['id']}"

    response = client.delete(path)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(path).status_code == 404
    assert client.get("/users").json() == []
    with Session(test_engine) as db:
        deleted = db.get(User, UUID(created_user["id"]))
        assert deleted.status == "deactivated"
        assert deleted.deleted_at is not None
        assert deleted.email is None
        assert deleted.mobile_e164 is None
        assert deleted.password_hash is None

    recreated = client.post("/users", json=user_payload)
    assert recreated.status_code == 201
    assert recreated.json()["id"] != created_user["id"]
