"""Migration tests. They run inside a throwaway schema and need DATABASE_URL; otherwise skipped."""
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv

from rivalbite.db.migrate import MIGRATIONS_DIR, migrate

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL not set")

EXPECTED_TABLES = {
    "owners", "businesses", "basket_prices", "competitors", "runs",
    "run_progress", "snapshots", "run_snapshots", "action_briefs", "schema_migrations",
}


@pytest.fixture
def conn():
    schema = "test_" + uuid.uuid4().hex[:8]
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute(f"CREATE SCHEMA {schema}")
        c.execute(f"SET search_path TO {schema}")
        c.autocommit = False
        try:
            yield c
        finally:
            c.rollback()
            c.autocommit = True
            c.execute(f"DROP SCHEMA {schema} CASCADE")


def tables(c):
    return {r[0] for r in c.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()")}


def test_creates_all_tables(conn):
    applied = migrate(conn)
    assert applied == [p.name for p in sorted(MIGRATIONS_DIR.glob("*.sql"))]
    assert EXPECTED_TABLES <= tables(conn)


def test_running_twice_applies_nothing_the_second_time(conn):
    migrate(conn)
    assert migrate(conn) == []


def test_run_status_is_constrained(conn):
    migrate(conn)
    conn.execute("INSERT INTO owners (email, password_hash) VALUES ('a@b.c', 'x')")
    conn.execute("INSERT INTO businesses (owner_id, name, service_area_id) VALUES (1, 'B', 'johar-town')")
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("INSERT INTO runs (business_id, status) VALUES (1, 'bogus')")
