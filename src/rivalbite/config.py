"""Settings read from the environment (.env). Never commit real values."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _flag(name: str) -> bool:
    return os.environ.get(name, "0").strip().lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Settings:
    database_url: str = ""
    jwt_secret: str = "change-me"
    olostep_api_key: str = ""
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"  # themes and Action phrasing
    groq_match_model: str = "openai/gpt-oss-20b"  # simple Basket matching, separate token budget
    fixtures_mode: bool = False
    auth_disabled_demo: bool = False
    snapshot_max_age_hours: float = 6.0
    default_competitors: int = 4
    max_competitors: int = 5
    token_hours: int = 24

    @property
    def jwt_secret_is_safe(self) -> bool:
        """False for the placeholder or a short secret: tokens signed with it could be forged."""
        return self.jwt_secret != "change-me" and len(self.jwt_secret) >= 32

    @classmethod
    def from_env(cls) -> Settings:
        e = os.environ.get
        return cls(
            database_url=e("DATABASE_URL", ""),
            jwt_secret=e("JWT_SECRET", "change-me"),
            olostep_api_key=e("OLOSTEP_API_KEY", ""),
            groq_api_key=e("GROQ_API_KEY", ""),
            groq_model=e("GROQ_MODEL") or "openai/gpt-oss-120b",
            groq_match_model=e("GROQ_MATCH_MODEL") or "openai/gpt-oss-20b",
            fixtures_mode=_flag("FIXTURES_MODE"),
            auth_disabled_demo=_flag("AUTH_DISABLED_DEMO"),
            snapshot_max_age_hours=float(e("SNAPSHOT_MAX_AGE_HOURS", "6")),
            default_competitors=int(e("DEFAULT_COMPETITORS", "4")),
            max_competitors=int(e("MAX_COMPETITORS", "5")),
        )
