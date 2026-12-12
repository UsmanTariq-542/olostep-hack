"""Snapshot cache tests. DB tests run in a throwaway schema and are skipped without DATABASE_URL."""
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv

from rivalbite.collect.cache import SnapshotCache, get_or_collect, normalize_url
from rivalbite.collect.snapshot import Collected, CollectError
from rivalbite.db.migrate import migrate
from rivalbite.models import MenuItem, Snapshot

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
URL = os.environ.get("DATABASE_URL")
needs_db = pytest.mark.skipif(not URL, reason="DATABASE_URL not set")

NOW = datetime(2026, 12, 12, 20, 0, tzinfo=UTC)
PAGE = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"
MAX_AGE = timedelta(hours=6)


def make(url: str = PAGE, fetched_at: datetime = NOW, price: int = 600) -> Collected:
    snap = Snapshot(restaurant="Eastern Oven", source_url=url, fetched_at=fetched_at, rating=4.8,
                    menu_items=[MenuItem(name="Zinger Burger", price_pkr=price)])
    return Collected(snapshot=snap, menu_markdown="# menu")


@pytest.mark.parametrize("raw", [
    PAGE,
    PAGE + "/",
    PAGE + "?srsltid=AfmBOor6hADCgfq",
    PAGE.replace("https://foodpanda.pk", "https://www.foodpanda.pk"),
    PAGE.replace("https://foodpanda.pk", "HTTPS://FoodPanda.pk"),
    PAGE + "#reviews",
])
def test_equivalent_urls_normalise_to_the_same_key(raw):
    assert normalize_url(raw) == normalize_url(PAGE) == "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"


def test_reviews_page_is_a_different_key():
    assert normalize_url(PAGE + "/reviews") != normalize_url(PAGE)


@pytest.fixture
def cache():
    schema = "test_" + uuid.uuid4().hex[:8]
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        admin.execute(f"SET search_path TO {schema}")
        migrate(admin)
        conn = psycopg.connect(URL, autocommit=True, options=f"-c search_path={schema}")
        try:
            yield SnapshotCache(conn)
        finally:
            conn.close()
            admin.execute(f"DROP SCHEMA {schema} CASCADE")


@needs_db
def test_stored_snapshot_comes_back_intact(cache):
    snapshot_id = cache.put(make())
    stored = cache.get_fresh(PAGE, MAX_AGE, now=NOW + timedelta(hours=1))
    assert stored.id == snapshot_id
    assert stored.collected.snapshot == make().snapshot
    assert stored.collected.menu_markdown == "# menu"


@needs_db
def test_snapshot_older_than_max_age_is_not_fresh(cache):
    cache.put(make())
    assert cache.get_fresh(PAGE, MAX_AGE, now=NOW + timedelta(hours=6, minutes=1)) is None
    assert cache.get_fresh(PAGE, MAX_AGE, now=NOW + timedelta(hours=5, minutes=59)) is not None


@needs_db
def test_nothing_cached_returns_none(cache):
    assert cache.get_fresh(PAGE, MAX_AGE, now=NOW) is None


@needs_db
def test_latest_of_two_snapshots_wins(cache):
    cache.put(make(fetched_at=NOW, price=600))
    cache.put(make(fetched_at=NOW + timedelta(hours=1), price=550))
    stored = cache.get_fresh(PAGE, MAX_AGE, now=NOW + timedelta(hours=2))
    assert stored.collected.snapshot.menu_items[0].price_pkr == 550


@needs_db
def test_url_variants_share_one_cache_entry(cache):
    cache.put(make(url=PAGE + "?srsltid=abc"))
    stored = cache.get_fresh("https://www.foodpanda.pk/restaurant/xexe/eastern-oven-johar-town/", MAX_AGE, now=NOW)
    assert stored is not None


@needs_db
async def test_get_or_collect_scrapes_once_then_uses_the_cache(cache):
    calls = []

    async def collect(scraper, url, **kw):
        calls.append(url)
        return make(url)

    first = await get_or_collect(cache, object(), PAGE, now=NOW, max_age=MAX_AGE, collect=collect)
    second = await get_or_collect(cache, object(), PAGE, now=NOW + timedelta(hours=1), max_age=MAX_AGE, collect=collect)
    assert len(calls) == 1
    assert first.from_cache is False and second.from_cache is True
    assert first.id == second.id


@needs_db
async def test_stale_cache_triggers_a_new_scrape_and_keeps_history(cache):
    calls = []

    async def collect(scraper, url, **kw):
        calls.append(url)
        return make(url, fetched_at=kw["now"])

    await get_or_collect(cache, object(), PAGE, now=NOW, max_age=MAX_AGE, collect=collect)
    later = await get_or_collect(cache, object(), PAGE, now=NOW + timedelta(hours=7), max_age=MAX_AGE, collect=collect)
    assert len(calls) == 2
    assert later.from_cache is False
    count = cache.conn.execute("SELECT count(*) FROM snapshots").fetchone()
    assert count[0] == 2  # old Snapshots are kept for the Change Log


@needs_db
async def test_failed_collection_is_not_cached(cache):
    async def collect(scraper, url, **kw):
        raise CollectError("menu stayed empty")

    with pytest.raises(CollectError):
        await get_or_collect(cache, object(), PAGE, now=NOW, max_age=MAX_AGE, collect=collect)
    count = cache.conn.execute("SELECT count(*) FROM snapshots").fetchone()
    assert count[0] == 0
