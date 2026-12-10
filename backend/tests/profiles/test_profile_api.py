"""Profile view/update, worker skills, reference data and password change (real PostgreSQL)."""

import secrets
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import select, text

from app.core.config import settings
from app.core.security import hash_password
from app.modules.auth import service as auth_service
from app.modules.catalog.models import Skill
from app.modules.locations.models import Area
from app.modules.profiles.models import ClientProfile, GigWorkerProfile, WorkerSkill
from app.modules.users.models import User

PASSWORD = "current-pass-123"
NEW_PASSWORD = "brand-new-pass-456"


@pytest.fixture(autouse=True)
def needs_migration_0006(pg_db):
    if not pg_db.scalar(text("select 1 from gig.platform_settings where key = 'max_skills_per_worker'")):
        pytest.fail("Database is missing migration 0006. Run: alembic upgrade head")


@pytest.fixture
def notices(monkeypatch):
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(auth_service, "send_notice_email", lambda to, subject, body: sent.append((to, subject)))
    return sent


def _token(user_id, seconds_ago: int = 30) -> str:
    """A login token issued a little in the past, so a password change clearly makes it older."""
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now - timedelta(seconds=seconds_ago), "exp": now + timedelta(hours=1)}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


@pytest.fixture
def make_user(pg_db):
    def make(roles=("worker",)) -> tuple[User, dict]:
        user = User(
            full_name="Profile Tester",
            email=f"profile-{secrets.token_hex(6)}@example.com",
            mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
            email_verified_at=datetime.now(timezone.utc) - timedelta(days=2),
            password_hash=hash_password(PASSWORD),
            password_updated_at=datetime.now(timezone.utc) - timedelta(days=2),
            status="active",
        )
        pg_db.add(user)
        pg_db.flush()
        if "client" in roles:
            pg_db.add(ClientProfile(user_id=user.id))
        if "worker" in roles:
            pg_db.add(GigWorkerProfile(user_id=user.id))
        pg_db.commit()
        return user, {"Authorization": f"Bearer {_token(user.id)}"}

    return make


@pytest.fixture
def area_ids(pg_db):
    return list(pg_db.scalars(select(Area.id).where(Area.is_active).order_by(Area.id).limit(2)))


@pytest.fixture
def skill_ids(pg_db):
    return list(pg_db.scalars(select(Skill.id).where(Skill.is_active).order_by(Skill.id).limit(3)))


# ---------- view ----------


def test_profile_needs_login(pg_client):
    assert pg_client.get("/profile/me").status_code == 401


def test_view_profile(pg_client, make_user):
    user, auth = make_user(roles=("client", "worker"))
    response = pg_client.get("/profile/me", headers=auth)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["full_name"] == "Profile Tester"
    assert body["email"] == user.email
    assert body["mobile"] == user.mobile_e164
    assert body["roles"] == ["client", "worker"]
    assert body["area_id"] is None and body["skill_ids"] == [] and body["bio"] == ""
    assert body["photo_url"] is None
    assert body["email_verified"] is True
    assert "mobile_verified" not in body


def test_reference_data(pg_client):
    skills = pg_client.get("/catalog/skills").json()
    divisions = pg_client.get("/locations/divisions").json()
    assert skills and {"id", "name", "category"} <= skills[0].keys()
    assert divisions and divisions[0]["districts"][0]["areas"][0]["name"]


# ---------- update details ----------


def test_update_is_saved(pg_client, pg_db, make_user, area_ids):
    user, auth = make_user(roles=("client", "worker"))
    response = pg_client.patch(
        "/profile/me",
        headers=auth,
        json={"full_name": "  New Name  ", "area_id": area_ids[0], "bio": "  I fix pipes.  "},
    )
    assert response.status_code == 200, response.text
    assert response.json()["full_name"] == "New Name"

    # Stored in the database, and returned by a fresh GET
    pg_db.expire_all()
    assert pg_db.get(User, user.id).full_name == "New Name"
    assert pg_db.get(ClientProfile, user.id).default_area_id == area_ids[0]
    worker = pg_db.get(GigWorkerProfile, user.id)
    assert worker.service_area_id == area_ids[0]
    assert worker.bio == "I fix pipes."
    again = pg_client.get("/profile/me", headers=auth).json()
    assert (again["full_name"], again["area_id"], again["bio"]) == ("New Name", area_ids[0], "I fix pipes.")


def test_area_can_be_changed_and_cleared(pg_client, make_user, area_ids):
    _, auth = make_user(roles=("worker",))
    pg_client.patch("/profile/me", headers=auth, json={"area_id": area_ids[0]})
    assert pg_client.patch("/profile/me", headers=auth, json={"area_id": area_ids[1]}).json()["area_id"] == area_ids[1]
    assert pg_client.patch("/profile/me", headers=auth, json={"area_id": None}).json()["area_id"] is None


def test_fields_left_out_are_unchanged(pg_client, make_user, area_ids):
    _, auth = make_user(roles=("worker",))
    pg_client.patch("/profile/me", headers=auth, json={"area_id": area_ids[0], "bio": "Bio"})
    body = pg_client.patch("/profile/me", headers=auth, json={"full_name": "Only Name"}).json()
    assert (body["full_name"], body["area_id"], body["bio"]) == ("Only Name", area_ids[0], "Bio")


def test_client_only_account_has_no_bio(pg_client, pg_db, make_user, area_ids):
    user, auth = make_user(roles=("client",))
    body = pg_client.patch("/profile/me", headers=auth, json={"bio": "ignored", "area_id": area_ids[0]}).json()
    assert body["bio"] == "" and body["area_id"] == area_ids[0]


@pytest.mark.parametrize(
    "payload",
    [{"full_name": "   "}, {"full_name": "x" * 101}, {"bio": "x" * 2001}, {"email": "new@example.com"}],
)
def test_invalid_details_are_rejected(pg_client, make_user, payload):
    _, auth = make_user()
    assert pg_client.patch("/profile/me", headers=auth, json=payload).status_code == 422


def test_unknown_area_is_rejected(pg_client, make_user):
    _, auth = make_user()
    response = pg_client.patch("/profile/me", headers=auth, json={"area_id": 999_999})
    assert response.status_code == 400
    assert response.json()["code"] == "unknown_area"


# ---------- skills ----------


def test_skills_are_saved_and_replaced(pg_client, pg_db, make_user, skill_ids):
    user, auth = make_user(roles=("worker",))
    first = pg_client.put("/profile/me/skills", headers=auth, json={"skill_ids": skill_ids[:2] + skill_ids[:1]})
    assert first.status_code == 200, first.text
    assert sorted(first.json()["skill_ids"]) == sorted(skill_ids[:2])  # duplicates dropped

    second = pg_client.put("/profile/me/skills", headers=auth, json={"skill_ids": skill_ids[1:3]})
    assert sorted(second.json()["skill_ids"]) == sorted(skill_ids[1:3])
    stored = set(pg_db.scalars(select(WorkerSkill.skill_id).where(WorkerSkill.worker_user_id == user.id)))
    assert stored == set(skill_ids[1:3])

    assert pg_client.put("/profile/me/skills", headers=auth, json={"skill_ids": []}).json()["skill_ids"] == []


def test_unknown_skill_is_rejected(pg_client, make_user, skill_ids):
    _, auth = make_user(roles=("worker",))
    response = pg_client.put("/profile/me/skills", headers=auth, json={"skill_ids": [skill_ids[0], 999_999]})
    assert response.status_code == 400 and response.json()["code"] == "unknown_skill"


def test_skill_limit(pg_client, pg_db, make_user, skill_ids):
    pg_db.execute(text("update gig.platform_settings set value_int = 2 where key = 'max_skills_per_worker'"))
    pg_db.commit()
    _, auth = make_user(roles=("worker",))
    response = pg_client.put("/profile/me/skills", headers=auth, json={"skill_ids": skill_ids[:3]})
    assert response.status_code == 400 and response.json()["code"] == "too_many_skills"


def test_clients_cannot_list_skills(pg_client, make_user, skill_ids):
    _, auth = make_user(roles=("client",))
    response = pg_client.put("/profile/me/skills", headers=auth, json={"skill_ids": skill_ids[:1]})
    assert response.status_code == 403


# ---------- change password ----------


def _change(client, auth, current=PASSWORD, new=NEW_PASSWORD):
    return client.post(
        "/auth/password/change", headers=auth, json={"current_password": current, "new_password": new}
    )


def _login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_change_password(pg_client, make_user, notices):
    user, old_auth = make_user()
    response = _change(pg_client, old_auth)
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    new_auth = {"Authorization": f"Bearer {response.json()['access_token']}"}

    assert pg_client.get("/profile/me", headers=old_auth).status_code == 401  # other logins signed out
    assert pg_client.get("/profile/me", headers=new_auth).status_code == 200  # this one continues
    assert _login(pg_client, user.email, PASSWORD).status_code == 401
    assert _login(pg_client, user.email, NEW_PASSWORD).status_code == 200
    assert notices == [(user.email, "Your GIG password was changed")]


def test_wrong_current_password(pg_client, pg_db, make_user, notices):
    user, auth = make_user()
    response = _change(pg_client, auth, current="not-my-password")
    assert response.status_code == 400 and response.json()["code"] == "wrong_current_password"
    pg_db.expire_all()
    assert pg_db.get(User, user.id).failed_login_attempts == 1
    assert _login(pg_client, user.email, PASSWORD).status_code == 200  # unchanged
    assert notices == []


def test_wrong_current_password_locks_after_limit(pg_client, make_user):
    _, auth = make_user()
    for _ in range(4):
        assert _change(pg_client, auth, current="wrong-guess-000").status_code == 400
    assert _change(pg_client, auth, current="wrong-guess-000").status_code == 429
    assert _change(pg_client, auth).status_code == 429  # even the right password, until the lock ends


def test_new_password_rules(pg_client, make_user):
    _, auth = make_user()
    assert _change(pg_client, auth, new="short").status_code == 422
    same = _change(pg_client, auth, new=PASSWORD)
    assert same.status_code == 400 and same.json()["code"] == "same_password"


def test_change_password_needs_login(pg_client):
    response = pg_client.post(
        "/auth/password/change", json={"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 401
