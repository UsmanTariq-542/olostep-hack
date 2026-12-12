"""Olostep stand-in that answers from tests/fixtures (real captured responses). Used when FIXTURES_MODE=1."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Self

from rivalbite.collect.cache import normalize_url
from rivalbite.olostep.client import OlostepError, ScrapeResult, SearchLink, _parse_json_object

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures"


class FixturesOlostep:
    def __init__(self, directory: Path = FIXTURES_DIR):
        self._pages: dict[str, dict[str, Any]] = {}
        self._search: list[SearchLink] = []
        for path in sorted(directory.glob("*.json")):
            capture = json.loads(path.read_text(encoding="utf-8"))
            if path.name.startswith("search."):
                links = (capture["response"].get("result") or {}).get("links") or []
                self._search = [SearchLink(l["url"], l.get("title") or "", l.get("description") or "") for l in links]
            elif path.name.endswith((".menu.json", ".reviews.json")):
                self._pages[normalize_url(capture["request"]["url_to_scrape"])] = capture["response"]

    async def answer(self, task: str, json_format: dict) -> dict:
        """Offline stand-in for Olostep Answers: the three Johar Town rivals whose captures we have."""
        rivals = [("Caprinos Johar Town", "caprinos-johar-town", "v70a"), ("Papa Johns Johar Town", "papa-johns-johar-town", "u3bx"),
                  ("Delish Pizza Bar Johar Town", "delish-pizza-bar-johar-town", "odd7")]
        return {"competitors": [{"name": n, "foodpanda_url": f"https://www.foodpanda.pk/restaurant/{c}/{s}?srsltid=demo",
                                 "area": "Johar Town, Lahore", "reason": "Captured example rival."} for n, s, c in rivals]}

    async def aclose(self) -> None:
        return None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def search(self, query: str, *, limit: int = 10, include_domains: list[str] | None = None) -> list[SearchLink]:
        return self._search[:limit]

    async def scrape(self, url: str, *, schema: dict | None = None, wait_before_scraping_ms: int | None = None) -> ScrapeResult:
        response = self._pages.get(normalize_url(url))
        if response is None:
            raise OlostepError(f"no fixture for {url}", status=404)
        result = response.get("result") or {}
        return ScrapeResult(
            url=url,
            json_content=_parse_json_object(result.get("json_content")),
            markdown=result.get("markdown_content"),
            scrape_id=response.get("id"),
        )

    async def map(self, url: str, *, top_n: int | None = None, search_query: str | None = None) -> list[str]:
        return []

    async def credits(self) -> int:
        return 0
