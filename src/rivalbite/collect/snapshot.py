"""Collect one Foodpanda restaurant into a Snapshot using Olostep's llm_extract.

Extraction output varies between calls (the same menu page returned 73, 56, 10, 8 and 0 items on
different attempts), so each page is validated and retried. A restaurant without a usable menu
fails; missing reviews do not.
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from rivalbite.models import MenuItem, Review, Snapshot
from rivalbite.olostep.client import OlostepError, ScrapeResult
from rivalbite.olostep.schemas import MENU_SCHEMA, REVIEWS_SCHEMA
from rivalbite.parse.prices import parse_deal, parse_price

MIN_MENU_ITEMS = 5  # fewer than this is treated as a failed extraction
MAX_ATTEMPTS = 3  # first try plus two retries
NON_RETRYABLE = {401, 402}  # bad key or no credits: retrying only wastes time


class Scraper(Protocol):
    async def scrape(
        self, url: str, *, schema: dict | None = None, wait_before_scraping_ms: int | None = None
    ) -> ScrapeResult: ...


class CollectError(Exception):
    """The restaurant could not be collected (for example the menu stayed empty)."""


@dataclass(frozen=True)
class Collected:
    snapshot: Snapshot
    menu_markdown: str | None  # kept so the cache can store it


async def collect_restaurant(
    scraper: Scraper,
    url: str,
    *,
    now: datetime | None = None,
    retry_delay: float = 1.0,
) -> Collected:
    """Scrape the menu page and the /reviews page (in parallel) and build a Snapshot."""
    reviews_url = url.rstrip("/") + "/reviews"
    menu_task = _scrape_valid(scraper, url, MENU_SCHEMA, _menu_ok, retry_delay)
    reviews_task = _scrape_valid(scraper, reviews_url, REVIEWS_SCHEMA, _reviews_ok, retry_delay)
    menu_result, reviews_result = await asyncio.gather(menu_task, reviews_task, return_exceptions=True)

    if isinstance(menu_result, OlostepError) and menu_result.status in NON_RETRYABLE:
        raise menu_result
    if isinstance(menu_result, BaseException) or menu_result is None:
        reason = menu_result if isinstance(menu_result, BaseException) else "menu stayed empty"
        raise CollectError(f"could not collect the menu for {url}: {reason}")
    if isinstance(reviews_result, OlostepError) and reviews_result.status in NON_RETRYABLE:
        raise reviews_result
    reviews_json = reviews_result.json_content if isinstance(reviews_result, ScrapeResult) else None

    menu = menu_result.json_content or {}
    snapshot = Snapshot(
        restaurant=_text(menu.get("restaurant")) or _name_from_url(url),
        source_url=url,
        fetched_at=now or datetime.now(UTC),
        rating=_parse_rating(menu.get("rating")),
        review_count=_text(menu.get("review_count")),
        menu_items=_menu_items(menu.get("menu_items")),
        deals=[parse_deal(text) for text in _strings(menu.get("deals"))],
        reviews=_reviews((reviews_json or {}).get("reviews")),
    )
    return Collected(snapshot=snapshot, menu_markdown=menu_result.markdown)


async def _scrape_valid(scraper, url, schema, is_ok, retry_delay) -> ScrapeResult | None:
    """Scrape until the extraction passes is_ok. Returns None if it never does; raises the last error."""
    last_error: OlostepError | None = None
    for attempt in range(MAX_ATTEMPTS):
        if attempt:
            await asyncio.sleep(retry_delay)
        try:
            result = await scraper.scrape(url, schema=schema)
        except OlostepError as exc:
            if exc.status in NON_RETRYABLE:
                raise
            last_error = exc
            continue
        last_error = None
        if is_ok(result.json_content or {}):
            return result
    if last_error is not None:
        raise last_error
    return None


def _menu_ok(data: dict) -> bool:
    return len(data.get("menu_items") or []) >= MIN_MENU_ITEMS


def _reviews_ok(data: dict) -> bool:
    return bool(data.get("reviews"))


def _menu_items(raw) -> list[MenuItem]:
    items = []
    for entry in raw or []:
        name = _text(entry.get("name")) if isinstance(entry, dict) else None
        if not name:
            continue
        price, is_minimum = parse_price(_text(entry.get("price_pkr")))
        items.append(
            MenuItem(
                name=name,
                size=_text(entry.get("size")),
                price_pkr=price,
                is_minimum=is_minimum,
                category=_text(entry.get("category")),
            )
        )
    return items


def _reviews(raw) -> list[Review]:
    reviews = []
    for entry in raw or []:
        text = _text(entry.get("text")) if isinstance(entry, dict) else None
        if text:
            reviews.append(Review(text=text, date=_text(entry.get("date")), rating=_parse_rating(entry.get("rating"))))
    return reviews


def _text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _strings(raw) -> list[str]:
    return [t for t in (_text(v) for v in raw or []) if t]


def _parse_rating(raw) -> float | None:
    match = re.match(r"\s*(\d+(?:\.\d+)?)", str(raw)) if raw is not None else None
    return float(match.group(1)) if match else None


def _name_from_url(url: str) -> str:
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    return slug.replace("-", " ").title()


def menu_items_from_extract(raw) -> list[MenuItem]:
    """Public helper: llm_extract `menu_items` list -> MenuItems with parsed prices."""
    return _menu_items(raw)
