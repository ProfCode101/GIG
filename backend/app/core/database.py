from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# Every table in schema.sql lives in the "gig" PostgreSQL schema.
DB_SCHEMA = "gig"


class Base(DeclarativeBase):
    metadata = MetaData(schema=DB_SCHEMA)


def sqlalchemy_url(database_url: str) -> URL:
    url = make_url(database_url)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    return url


engine = create_engine(sqlalchemy_url(settings.DATABASE_URL)) if settings.DATABASE_URL else None

SessionLocal = sessionmaker(bind=engine)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
