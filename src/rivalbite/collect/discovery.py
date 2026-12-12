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


ANSWER_SHAPE = {"competitors": [{"name": "", "foodpanda_url": "", "area": "", "reason": ""}]}


def answer_task(business: Business, cuisine: str, limit: int) -> str:
    area = AREAS_BY_ID[business.service_area_id].name
    return (
        f"Find {limit + 2} popular {cuisine} restaurants in {area}, Lahore, Pakistan that are listed on Foodpanda "
        f"Pakistan (foodpanda.pk) and compete directly with '{business.name}': the same kind of food, similar "
        "price level and well-established. For each give the restaurant name, its exact foodpanda.pk restaurant "
        "page URL, the area, and a short reason with its Foodpanda rating if known. "
        f"Do not include '{business.name}' itself."
    )


def competitors_from_answer(data: dict, business: Business, cuisine: str, limit: int) -> list[Competitor]:
    """Valid Foodpanda restaurant pages from an Olostep Answer, without the Owner's own page or duplicates."""
    own = canonical_restaurant_url(business.foodpanda_url) if business.foodpanda_url else None
    seen: set[str] = {own} if own else set()
    found: list[Competitor] = []
    for entry in data.get("competitors") or []:
        if not isinstance(entry, dict):
            continue
        url = canonical_restaurant_url(str(entry.get("foodpanda_url") or ""))
        if url is None or url in seen:
            continue
        seen.add(url)
        area = str(entry.get("area") or "").strip() or AREAS_BY_ID[business.service_area_id].name
        reason = str(entry.get("reason") or "").strip()
        why = f"Same-tier {cuisine} rival in {area}" + (f". {reason}" if reason else "")
        found.append(Competitor(name=str(entry.get("name") or "").strip() or name_from_url(url), foodpanda_url=url,
                                similarity_reason=why[:300]))
    return found[:limit]


async def discover_competitors(
    searcher: Searcher, business: Business, *, limit: int = 4, cuisine: str | None = None
) -> list[Competitor]:
    """Same-category rivals from Olostep Answers; falls back to Olostep Search when Answers gives too few."""
    answer = getattr(searcher, "answer", None)
    if answer is not None and cuisine:
        try:
            data = await answer(answer_task(business, cuisine, limit), ANSWER_SHAPE)
            found = competitors_from_answer(data, business, cuisine, limit)
            if len(found) >= 2:
                return found
        except Exception:  # noqa: BLE001  Answers is best effort; Search below still works
            pass
    areas = search_areas(business.service_area_id)
    topic = f"{cuisine} restaurants" if cuisine and cuisine != "fast food" else "pizza and fast food restaurants"

    async def one(area: str) -> list[tuple[str, str]]:
        found = await searcher.search(f"{topic} in {area} Lahore", limit=10, include_domains=["foodpanda.pk"])
        return [(link.url, area) for link in found]

    # own area's results come first because gather keeps the order of `areas`
    results = await asyncio.gather(*(one(a) for a in areas))
    return rank_candidates([item for batch in results for item in batch], business.foodpanda_url, limit)
