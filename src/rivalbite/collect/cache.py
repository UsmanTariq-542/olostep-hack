"""Shared Snapshot cache in PostgreSQL, keyed by page URL.

Uses a synchronous psycopg connection on purpose: psycopg's async mode does not work on Windows'
default event loop. `get_or_collect` runs the DB calls in a worker thread so it stays awaitable.

Competitor pages are public, so one Snapshot is shared by every Owner. A Snapshot younger than
`max_age` is reused instead of scraping again (saves Olostep credits). Old Snapshots are kept:
the Change Log compares them across Runs.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import psycopg

from rivalbite.collect.snapshot import Collected, Scraper, collect_restaurant
from rivalbite.models import Snapshot

DEFAULT_MAX_AGE = timedelta(hours=6)


def normalize_url(url: str) -> str:
    """Cache key: lowercase host without www, no query string, fragment or trailing slash."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    return f"{parts.scheme.lower()}://{host}{parts.path.rstrip('/')}"


@dataclass(frozen=True)
class StoredSnapshot:
    id: int
    collected: Collected
    from_cache: bool = True


class SnapshotCache:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def put(self, collected: Collected) -> int:
        snap = collected.snapshot
        cur = self.conn.execute(
            "INSERT INTO snapshots (source_url, fetched_at, data, markdown) "
            "VALUES (%s, %s, %s::jsonb, %s) RETURNING id",
            (normalize_url(snap.source_url), snap.fetched_at, snap.model_dump_json(), collected.menu_markdown),
        )
        return cur.fetchone()[0]

    def get_fresh(self, url: str, max_age: timedelta, *, now: datetime | None = None) -> StoredSnapshot | None:
        """The newest Snapshot for this URL that is not older than max_age, or None."""
        now = now or datetime.now(UTC)
        cur = self.conn.execute(
            "SELECT id, data, markdown FROM snapshots "
            "WHERE source_url = %s AND fetched_at >= %s AND fetched_at <= %s "
            "ORDER BY fetched_at DESC, id DESC LIMIT 1",
            (normalize_url(url), now - max_age, now),
        )
        row = cur.fetchone()
        if row is None:
            return None
        snapshot_id, data, markdown = row
        collected = Collected(snapshot=Snapshot.model_validate(data), menu_markdown=markdown)
        return StoredSnapshot(id=snapshot_id, collected=collected, from_cache=True)


async def get_or_collect(
    cache: SnapshotCache,
    scraper: Scraper,
    url: str,
    *,
    now: datetime | None = None,
    max_age: timedelta = DEFAULT_MAX_AGE,
    collect: Callable[..., Awaitable[Collected]] = collect_restaurant,
) -> StoredSnapshot:
    """Return a fresh cached Snapshot, or scrape, store and return a new one. Failures are not cached."""
    now = now or datetime.now(UTC)
    cached = await asyncio.to_thread(cache.get_fresh, url, max_age, now=now)
    if cached is not None:
        return cached
    collected = await collect(scraper, url, now=now)
    snapshot_id = await asyncio.to_thread(cache.put, collected)
    return StoredSnapshot(id=snapshot_id, collected=collected, from_cache=False)
