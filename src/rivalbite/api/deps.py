"""FastAPI dependencies: settings, database connection, Olostep client, current Owner."""
from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from functools import lru_cache

import psycopg
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from rivalbite.auth.security import decode_token
from rivalbite.config import Settings
from rivalbite.db.connection import connect
from rivalbite.llm.groq import GroqClient
from rivalbite.olostep.client import OlostepClient
from rivalbite.olostep.fixtures_client import FixturesOlostep
from rivalbite.runs.orchestrator import RunContext

DEMO_EMAIL = "demo@rivalbite.local"
_bearer = HTTPBearer(auto_error=False)


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()


def get_db(settings: Settings = Depends(get_settings)) -> Iterator[psycopg.Connection]:
    conn = connect(settings)
    try:
        yield conn
    finally:
        conn.close()


async def get_olostep(settings: Settings = Depends(get_settings)) -> AsyncIterator[OlostepClient | FixturesOlostep]:
    if settings.fixtures_mode:  # offline demo and development: answers come from tests/fixtures
        yield FixturesOlostep()
        return
    if not settings.olostep_api_key:
        raise HTTPException(503, "OLOSTEP_API_KEY is not configured")
    async with OlostepClient(settings.olostep_api_key) as client:
        yield client


def require_safe_secret(settings: Settings) -> None:
    if not settings.jwt_secret_is_safe:
        raise HTTPException(503, "JWT_SECRET is not set to a long random value (see .env.example)")


def current_owner_id(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    conn: psycopg.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> int:
    if settings.auth_disabled_demo:  # cut-line fallback: everyone is the seeded demo Owner
        return conn.execute(
            "INSERT INTO owners (email, password_hash) VALUES (%s, 'disabled') "
            "ON CONFLICT (email) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (DEMO_EMAIL,),
        ).fetchone()[0]
    require_safe_secret(settings)
    owner_id = decode_token(creds.credentials, settings.jwt_secret) if creds else None
    if owner_id is None or conn.execute("SELECT 1 FROM owners WHERE id = %s", (owner_id,)).fetchone() is None:
        raise HTTPException(401, "Not authenticated")
    return owner_id


async def get_groq(settings: Settings = Depends(get_settings)) -> AsyncIterator[GroqClient | None]:
    """Groq client, or None when no key is set (callers then fall back to rules and plain facts)."""
    if not settings.groq_api_key:
        yield None
        return
    async with GroqClient(settings.groq_api_key, settings.groq_model) as client:
        yield client


@asynccontextmanager
async def _no_groq():
    yield None


def get_run_context(settings: Settings = Depends(get_settings)) -> RunContext:
    """What a background Run uses. Factories, not live clients: the Run outlives the request."""
    if settings.fixtures_mode:
        olostep = FixturesOlostep
    elif settings.olostep_api_key:
        def olostep():
            return OlostepClient(settings.olostep_api_key)
    else:
        raise HTTPException(503, "OLOSTEP_API_KEY is not configured")

    def groq():
        return GroqClient(settings.groq_api_key, settings.groq_model) if settings.groq_api_key else _no_groq()

    return RunContext(settings=settings, connect=lambda: connect(settings), olostep=olostep, groq=groq)
