"""Auth tests run against the real PostgreSQL database (the models use PostgreSQL-only checks).

Each test runs inside one transaction that is rolled back at the end, so nothing is left behind.
The service's own commits only release savepoints inside that transaction.
Start the database first:  docker compose up -d postgres  (and apply migrations).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.database import engine, get_db
from app.main import app


@pytest.fixture
def pg_db():
    if engine is None:
        pytest.skip("DATABASE_URL is not set")
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable at DATABASE_URL")

    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        has_setting = session.scalar(
            text("select 1 from gig.platform_settings where key = 'sms_reset_token_ttl_seconds'")
        )
        if not has_setting:
            pytest.fail("Database is missing migration 0004. Run: alembic upgrade head")
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def pg_client(pg_db, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: pg_db)
    with TestClient(app) as client:
        yield client
