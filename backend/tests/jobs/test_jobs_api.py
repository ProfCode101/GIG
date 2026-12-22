import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import create_access_token
from app.modules.catalog.models import Category, Skill
from app.modules.jobs.models import Job
from app.modules.locations.models import Area
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User


@pytest.fixture
def account_headers(pg_db, monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "job-tests-signing-key")

    def make(role):
        user = User(
            full_name="Task API Tester",
            email=f"task-{secrets.token_hex(8)}@example.com",
            mobile_e164=f"+88017{secrets.randbelow(10**8):08d}",
            email_verified_at=datetime.now(timezone.utc),
            status="active",
            # [rabeya] posting needs an admin-verified account now
            verification_status="verified",
            verified_at=datetime.now(timezone.utc),
        )
        pg_db.add(user)
        pg_db.flush()
        profile = ClientProfile if role == "client" else GigWorkerProfile
        pg_db.add(profile(user_id=user.id))
        pg_db.commit()
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

    return make


@pytest.fixture
def payload(pg_db):
    category_id = pg_db.scalar(select(Category.id).where(Category.is_active).order_by(Category.id).limit(1))
    assert category_id is not None, "Apply migration 0006 to seed categories"
    return {
        "category_id": category_id,
        "title": "Translate a short article",
        "description": "Translate the article into Bengali.",
        "budget_tk": 500,
        "duration_value": 2,
        "duration_unit": "days",
        "deadline_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
    }


def test_task_crud_and_permissions(pg_client, pg_db, account_headers, payload):
    client, other_client, worker = (account_headers(role) for role in ("client", "client", "worker"))

    assert pg_client.get("/jobs").status_code == 401
    assert pg_client.post("/jobs", json=payload).status_code == 401
    assert pg_client.post("/jobs", headers=worker, json=payload).status_code == 403

    created = pg_client.post("/jobs", headers=client, json=payload)
    assert created.status_code == 201, created.text
    task = created.json()
    path = f"/jobs/{task['id']}"
    assert task["status"] == "posted"
    assert pg_client.get(path, headers=worker).json()["title"] == payload["title"]
    assert pg_client.get(path, headers=other_client).status_code == 200
    assert task["id"] in {row["id"] for row in pg_client.get("/jobs", headers=worker).json()}

    for unauthorized in (worker, other_client):
        assert pg_client.patch(path, headers=unauthorized, json={"title": "Changed"}).status_code == 403
        assert pg_client.delete(path, headers=unauthorized).status_code == 403

    updated = pg_client.patch(path, headers=client, json={"title": "  Proofread the article  "})
    assert updated.status_code == 200, updated.text
    assert updated.json()["title"] == "Proofread the article"
    assert updated.json()["description"] == payload["description"]

    deleted = pg_client.delete(path, headers=client)
    assert deleted.status_code == 204, deleted.text
    assert pg_client.get(path, headers=worker).status_code == 404
    assert pg_client.delete(path, headers=client).status_code == 404
    assert task["id"] not in {row["id"] for row in pg_client.get("/jobs", headers=worker).json()}
    saved = pg_db.get(Job, UUID(task["id"]))
    assert saved.deleted_at is not None
    assert saved.status == "cancelled"


def test_task_location_validation_and_lifecycle(pg_client, pg_db, account_headers, payload):
    client = account_headers("client")
    no_area = {**payload, "is_remote": False}
    assert pg_client.post("/jobs", json=no_area, headers=client).status_code == 422

    area_id = pg_db.scalar(select(Area.id).where(Area.is_active).order_by(Area.id).limit(1))
    assert area_id is not None, "Apply migration 0006 to seed areas"
    created = pg_client.post("/jobs", json={**no_area, "area_id": area_id}, headers=client)
    assert created.status_code == 201, created.text
    task = created.json()
    path = f"/jobs/{task['id']}"
    assert task["area_id"] == area_id
    assert task["district_id"] and task["division_id"]

    assert pg_client.patch(path, json={"title": None}, headers=client).status_code == 422
    assert pg_client.patch(path, json={"area_id": None}, headers=client).status_code == 422
    updated = pg_client.patch(path, json={"is_remote": True}, headers=client)
    assert updated.status_code == 200, updated.text
    assert all(updated.json()[field] is None for field in ("area_id", "district_id", "division_id"))

    job = pg_db.get(Job, UUID(task["id"]))
    job.status = "funded"
    pg_db.commit()
    assert pg_client.patch(path, json={"title": "Changed"}, headers=client).status_code == 409
    assert pg_client.delete(path, headers=client).status_code == 409


def test_budget_is_in_whole_taka_with_a_100_tk_minimum(pg_client, pg_db, account_headers, payload):
    client = account_headers("client")

    assert pg_client.post("/jobs", json={**payload, "budget_tk": 99}, headers=client).status_code == 422
    created = pg_client.post("/jobs", json={**payload, "budget_tk": 100}, headers=client)
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["budget_tk"] == 100
    assert "budget_poisha" not in task
    assert pg_db.get(Job, UUID(task["id"])).budget_poisha == 10_000

    path = f"/jobs/{task['id']}"
    assert pg_client.patch(path, json={"budget_tk": 99}, headers=client).status_code == 422
    assert pg_client.patch(path, json={"budget_tk": 100.5}, headers=client).status_code == 422
    updated = pg_client.patch(path, json={"budget_tk": 125}, headers=client)
    assert updated.status_code == 200, updated.text
    assert pg_client.get(path, headers=client).json()["budget_tk"] == 125
    assert pg_db.get(Job, UUID(task["id"])).budget_poisha == 12_500


def test_job_saves_and_replaces_catalog_skills(pg_client, pg_db, account_headers, payload):
    client = account_headers("client")
    skill_ids = list(pg_db.scalars(select(Skill.id).where(Skill.is_active).order_by(Skill.id).limit(6)))
    assert len(skill_ids) == 6, "Apply migration 0006 to seed the skill catalog"
    first, second, third, *_ = skill_ids

    for invalid in ([first, first], [2147483647], skill_ids):
        rejected = pg_client.post("/jobs", headers=client, json={**payload, "skill_ids": invalid})
        assert rejected.status_code == 422, rejected.text

    created = pg_client.post("/jobs", headers=client, json={**payload, "skill_ids": [first, second]})
    assert created.status_code == 201, created.text
    task = created.json()
    path = f"/jobs/{task['id']}"
    assert task["skill_ids"] == [first, second]
    assert pg_client.get(path, headers=client).json()["skill_ids"] == [first, second]

    updated = pg_client.patch(path, headers=client, json={"skill_ids": [second, third]})
    assert updated.status_code == 200, updated.text
    assert updated.json()["skill_ids"] == [second, third]
    unchanged = pg_client.patch(path, headers=client, json={"title": "New title"})
    assert unchanged.json()["skill_ids"] == [second, third]
    cleared = pg_client.patch(path, headers=client, json={"skill_ids": []})
    assert cleared.json()["skill_ids"] == []
