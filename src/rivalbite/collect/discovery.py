"""Find nearby Foodpanda restaurants that could be a Business's Competitors."""
from __future__ import annotations

import asyncio
import re
from typing import Protocol
from urllib.parse import urlsplit

from rivalbite.data.service_areas import AREAS_BY_ID
from rivalbite.models import Business, Competitor
from rivalbite.olostep.client import SearchLink

_PATH = re.compile(r"^/restaurant/[a-z0-9]+/[a-z0-9-]+$", re.IGNORECASE)


class Searcher(Protocol):
    async def search(self, query: str, *, limit: int = 10, include_domains: list[str] | None = None) -> list[SearchLink]: ...


def canonical_restaurant_url(raw: str) -> str | None:
    """https://foodpanda.pk/restaurant/<code>/<slug>, or None if this is not a restaurant page."""
    parts = urlsplit((raw or "").strip())
    if parts.scheme not in {"http", "https"} or (parts.hostname or "").lower().removeprefix("www.") != "foodpanda.pk":
        return None
    path = re.sub(r"/reviews$", "", parts.path.rstrip("/"), flags=re.IGNORECASE)
    if parts.username or parts.password or not _PATH.match(path):
        return None
    return "https://foodpanda.pk" + path.lower()


def name_from_url(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").title()


def search_areas(service_area_id: str) -> list[str]:
    """The Business's area first, then up to two neighbours."""
    area = AREAS_BY_ID[service_area_id]
    return [area.name] + [AREAS_BY_ID[n].name for n in area.neighbours[:2]]


def rank_candidates(links: list[tuple[str, str]], own_url: str | None, limit: int) -> list[Competitor]:
    """links: (url, area name searched) in result order. Own area first; drops own page and duplicates."""
    own = canonical_restaurant_url(own_url) if own_url else None
    seen: set[str] = {own} if own else set()
    ranked: list[tuple[int, int, str, str]] = []
    for position, (raw, area) in enumerate(links):
        url = canonical_restaurant_url(raw)
        if url is None or url in seen:
            continue
        seen.add(url)
        ranked.append((position, 0, url, area))
    return [
        Competitor(name=name_from_url(url), foodpanda_url=url, similarity_reason=f"Listed in {area}")
        for _, _, url, area in ranked[:limit]
    ]


async def discover_competitors(searcher: Searcher, business: Business, *, limit: int = 4) -> list[Competitor]:
    areas = search_areas(business.service_area_id)

    async def one(area: str) -> list[tuple[str, str]]:
        found = await searcher.search(f"pizza and fast food restaurants in {area} Lahore", limit=10, include_domains=["foodpanda.pk"])
        return [(link.url, area) for link in found]

    # own area's results come first because gather keeps the order of `areas`
    results = await asyncio.gather(*(one(a) for a in areas))
    return rank_candidates([item for batch in results for item in batch], business.foodpanda_url, limit)
