from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, engine, get_db
from app.main import app


@pytest.fixture
def test_engine():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def prepare_sqlite(connection, _record):
        # Emulate the PostgreSQL schema and UUID default for API tests.
        connection.execute("ATTACH DATABASE ':memory:' AS gig")
        connection.create_function("gen_random_uuid", 0, lambda: uuid4().hex)

    try:
        Base.metadata.create_all(engine)
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def client(test_engine, monkeypatch):
    def get_test_db():
        with Session(test_engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, get_test_db)
    with TestClient(app) as test_client:
        yield test_client


# ---------- real PostgreSQL ----------
# For tests whose models use PostgreSQL-only checks (auth, profiles).
# Each test runs inside one transaction that is rolled back at the end, so nothing is left behind.
# The service's own commits only release savepoints inside that transaction.
# Start the database first:  docker compose up -d postgres  (and apply migrations).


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
