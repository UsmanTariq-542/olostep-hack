"""collect_restaurant tests. The Olostep client is faked; responses are the real captures in tests/fixtures."""
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rivalbite.collect.snapshot import CollectError, collect_restaurant
from rivalbite.olostep.client import OlostepError, ScrapeResult

FIX = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 12, 20, 0, tzinfo=UTC)
EASTERN = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"
DELISH = "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town"


def captured(name: str) -> ScrapeResult:
    """A ScrapeResult built the same way the real client builds it from a captured response."""
    response = json.loads((FIX / name).read_text(encoding="utf-8"))["response"]
    result = response["result"]
    return ScrapeResult(
        url="", json_content=json.loads(result["json_content"]), markdown=result.get("markdown_content"),
    )


def empty() -> ScrapeResult:
    return ScrapeResult(url="", json_content={"menu_items": [], "deals": [], "reviews": []}, markdown=None)


class FakeScraper:
    """Answers each URL from a list of outcomes (ScrapeResult or OlostepError), one per call."""

    def __init__(self, outcomes: dict[str, list]):
        self.outcomes = {url: list(items) for url, items in outcomes.items()}
        self.calls: list[str] = []

    async def scrape(self, url, *, schema=None, wait_before_scraping_ms=None):
        self.calls.append(url)
        queue = self.outcomes[url]
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def collect(scraper, url=EASTERN, **kw):
    return collect_restaurant(scraper, url, now=NOW, retry_delay=0, **kw)


async def test_eastern_oven_snapshot_from_real_capture():
    scraper = FakeScraper({EASTERN: [captured("eastern-oven.menu.json")],
                           EASTERN + "/reviews": [captured("eastern-oven.reviews.json")]})
    snap = (await collect(scraper)).snapshot
    assert snap.source_url == EASTERN
    assert snap.fetched_at == NOW
    assert snap.restaurant
    assert snap.rating == pytest.approx(4.8)
    assert snap.review_count == "5000+"
    assert len(snap.menu_items) == 33
    assert all(item.name for item in snap.menu_items)
    assert any(item.price_pkr and item.price_pkr > 0 for item in snap.menu_items)
    assert snap.deals and any(d.price_pkr for d in snap.deals)
    assert len(snap.reviews) == 29
    assert all(r.text for r in snap.reviews)


async def test_from_prices_are_flagged_as_minimum():
    scraper = FakeScraper({DELISH: [captured("delish-pizza-bar.menu.json")],
                           DELISH + "/reviews": [captured("delish-pizza-bar.reviews.json")]})
    snap = (await collect(scraper, DELISH)).snapshot
    minimum = [i for i in snap.menu_items if i.is_minimum]
    assert minimum and all(i.price_pkr for i in minimum)
    assert len(snap.menu_items) >= 5


async def test_menu_markdown_is_kept_for_the_cache():
    menu = captured("eastern-oven.menu.json")
    scraper = FakeScraper({EASTERN: [menu], EASTERN + "/reviews": [captured("eastern-oven.reviews.json")]})
    assert (await collect(scraper)).menu_markdown == menu.markdown


async def test_empty_menu_is_retried_then_succeeds():
    scraper = FakeScraper({EASTERN: [empty(), captured("eastern-oven.menu.json")],
                           EASTERN + "/reviews": [captured("eastern-oven.reviews.json")]})
    snap = (await collect(scraper)).snapshot
    assert len(snap.menu_items) == 33
    assert scraper.calls.count(EASTERN) == 2


async def test_menu_that_stays_empty_fails_after_three_attempts():
    scraper = FakeScraper({EASTERN: [empty()], EASTERN + "/reviews": [captured("eastern-oven.reviews.json")]})
    with pytest.raises(CollectError) as err:
        await collect(scraper)
    assert scraper.calls.count(EASTERN) == 3
    assert "menu" in str(err.value)


async def test_tiny_menu_counts_as_failed_extraction():
    tiny = ScrapeResult(url="", json_content={"menu_items": [{"name": "Fries", "price_pkr": "Rs. 100"}] * 4,
                                              "deals": []}, markdown=None)
    scraper = FakeScraper({EASTERN: [tiny], EASTERN + "/reviews": [empty()]})
    with pytest.raises(CollectError):
        await collect(scraper)


async def test_reviews_may_stay_empty_without_failing_the_restaurant():
    scraper = FakeScraper({EASTERN: [captured("eastern-oven.menu.json")], EASTERN + "/reviews": [empty()]})
    snap = (await collect(scraper)).snapshot
    assert snap.reviews == []
    assert scraper.calls.count(EASTERN + "/reviews") == 3
    assert len(snap.menu_items) == 33


async def test_transient_olostep_error_is_retried():
    scraper = FakeScraper({EASTERN: [OlostepError("rate limit", status=429), captured("eastern-oven.menu.json")],
                           EASTERN + "/reviews": [captured("eastern-oven.reviews.json")]})
    assert len((await collect(scraper)).snapshot.menu_items) == 33


@pytest.mark.parametrize("status", [401, 402])
async def test_key_and_credit_errors_are_not_retried(status):
    scraper = FakeScraper({EASTERN: [OlostepError("no", status=status)], EASTERN + "/reviews": [empty()]})
    with pytest.raises(OlostepError):
        await collect(scraper)
    assert scraper.calls.count(EASTERN) == 1


@pytest.mark.parametrize("raw, expected", [("4.8/5", 4.8), ("4.7", 4.7), ("4.6/5 stars", 4.6), (None, None), ("n/a", None)])
async def test_rating_is_parsed_from_text(raw, expected):
    menu = captured("eastern-oven.menu.json")
    menu = ScrapeResult(url="", json_content={**menu.json_content, "rating": raw}, markdown=None)
    scraper = FakeScraper({EASTERN: [menu], EASTERN + "/reviews": [empty()]})
    assert (await collect(scraper)).snapshot.rating == expected


async def test_trailing_slash_in_url_is_handled():
    scraper = FakeScraper({EASTERN + "/": [captured("eastern-oven.menu.json")],
                           EASTERN + "/reviews": [captured("eastern-oven.reviews.json")]})
    snap = (await collect(scraper, EASTERN + "/")).snapshot
    assert EASTERN + "/reviews" in scraper.calls
    assert snap.source_url == EASTERN + "/"
