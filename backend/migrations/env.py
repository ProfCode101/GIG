from alembic import context
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401  (imports every app/modules/<feature>/models.py)
from app.core.config import settings
from app.core.database import DB_SCHEMA, Base, sqlalchemy_url

if not settings.DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL before running migrations")

url = sqlalchemy_url(settings.DATABASE_URL)
target_metadata = Base.metadata


def include_name(name: str | None, type_: str, parent_names: dict) -> bool:
    # Only compare the "gig" schema. Anything else (e.g. the legacy public.users table
    # from 0001_create_users) is left alone instead of being proposed for DROP.
    if type_ == "schema":
        return name == DB_SCHEMA
    return True


# Expression indexes that Alembic cannot compare: PostgreSQL stores the expression in a
# normalized form, so autogenerate would propose DROP + CREATE on every run. They are created
# by migration 0002; change them with a hand-written migration.
UNCOMPARABLE_INDEXES = {"jobs_browse_fts"}


def include_object(obj, name: str | None, type_: str, reflected: bool, compare_to) -> bool:
    return not (type_ == "index" and name in UNCOMPARABLE_INDEXES)


configure_options = {
    "target_metadata": target_metadata,
    "include_schemas": True,
    "include_name": include_name,
    "include_object": include_object,
}

if context.is_offline_mode():
    context.configure(url=url, literal_binds=True, **configure_options)
    with context.begin_transaction():
        context.run_migrations()
else:
    connectable = create_engine(url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, **configure_options)
        with context.begin_transaction():
            context.run_migrations()
