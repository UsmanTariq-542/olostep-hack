"""One short-lived synchronous connection per request (psycopg async is not usable on Windows)."""
import psycopg

from rivalbite.config import Settings


def connect(settings: Settings) -> psycopg.Connection:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    return psycopg.connect(settings.database_url, autocommit=True)
