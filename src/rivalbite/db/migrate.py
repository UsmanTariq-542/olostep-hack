"""Apply db/migrations/*.sql in filename order, once each.

Usage: uv run python -m rivalbite.db.migrate
Reads DATABASE_URL from the environment or .env. Applied files are recorded in
the schema_migrations table, so running it again is safe.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS_DIR = REPO_ROOT / "db" / "migrations"


def migrate(conn: psycopg.Connection, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    """Apply pending migrations on an open connection. Returns the filenames applied."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "filename text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
    )
    conn.commit()
    done = {row[0] for row in conn.execute("SELECT filename FROM schema_migrations")}
    applied: list[str] = []
    for path in sorted(migrations_dir.glob("*.sql")):
        if path.name in done:
            continue
        with conn.transaction():  # a failed file leaves nothing half-applied
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (filename) VALUES (%s)", (path.name,))
        applied.append(path.name)
    return applied


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set (see .env.example)", file=sys.stderr)
        return 1
    with psycopg.connect(url) as conn:
        applied = migrate(conn)
    print("applied: " + ", ".join(applied) if applied else "nothing to apply, schema is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
