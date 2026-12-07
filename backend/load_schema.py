"""One-time helper: loads gig_schema.sql into the database from DATABASE_URL."""

from pathlib import Path

from sqlalchemy import text

from app.core.database import engine

SCHEMA_FILE = Path(__file__).parent / "gig_schema.sql"


def main() -> None:
    if engine is None:
        raise SystemExit("DATABASE_URL is missing in your .env file.")
    if not SCHEMA_FILE.exists():
        raise SystemExit(f"Cannot find {SCHEMA_FILE}")

    # Safety check: do nothing if the gig schema is already there
    with engine.connect() as conn:
        exists = conn.execute(text("select 1 from pg_namespace where nspname = 'gig'")).first()
    if exists:
        raise SystemExit("Schema 'gig' already exists. Nothing was changed.")

    sql = SCHEMA_FILE.read_text(encoding="utf-8-sig")
    print("Loading the schema, this takes a few seconds...")

    raw = engine.raw_connection()
    try:
        conn = raw.driver_connection
        conn.autocommit = True  # the file has its own BEGIN and COMMIT
        try:
            conn.execute(sql)
            print("Schema loaded.")
        except Exception as error:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            print("FAILED. Nothing was saved. The error was:")
            print(error)
            return
    finally:
        raw.close()

    with engine.connect() as conn:
        count = conn.execute(
            text("select count(*) from information_schema.tables where table_schema = 'gig'")
        ).scalar()
    print("tables in gig:", count)


main()