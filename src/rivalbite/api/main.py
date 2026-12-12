"""FastAPI app. Run: uv run uvicorn rivalbite.api.main:app --reload"""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rivalbite.api import auth, competitors, runs, setup
from rivalbite.api.deps import get_settings
from rivalbite.config import Settings

DEV_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173", "http://127.0.0.1:4173"]


def create_app() -> FastAPI:
    app = FastAPI(title="RivalBite API")
    app.add_middleware(CORSMiddleware, allow_origins=DEV_ORIGINS, allow_methods=["*"], allow_headers=["*"])

    @app.get("/health")
    def health(settings: Settings = Depends(get_settings)):
        return {"status": "ok", "fixtures_mode": settings.fixtures_mode}

    for module in (auth, setup, competitors, runs):
        app.include_router(module.router)
    return app


app = create_app()
