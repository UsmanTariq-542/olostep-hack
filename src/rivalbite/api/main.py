"""FastAPI app. Run: uv run uvicorn rivalbite.api.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rivalbite.api import auth, competitors, runs, setup
from rivalbite.api.deps import get_settings
from rivalbite.config import Settings
from rivalbite.db.connection import connect
from rivalbite.runs.orchestrator import mark_stale_runs

log = logging.getLogger("rivalbite.api")

DEV_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173", "http://127.0.0.1:4173"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """A restart kills in-flight Runs; mark them failed so the UI never waits on them forever."""
    settings = get_settings()
    if settings.database_url:
        try:
            with connect(settings) as conn:
                mark_stale_runs(conn)
        except Exception:  # noqa: BLE001  the API must still start if the database is down
            log.warning("Could not clean up stale runs at startup", exc_info=True)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="RivalBite API", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=DEV_ORIGINS, allow_methods=["*"], allow_headers=["*"])

    @app.get("/health")
    def health(settings: Settings = Depends(get_settings)):
        return {"status": "ok", "fixtures_mode": settings.fixtures_mode}

    for module in (auth, setup, competitors, runs):
        app.include_router(module.router)
    return app


app = create_app()
