"""Execute one Run: collect Snapshots, match, analyse, build the Action Brief, store it.

Steps follow docs/TDD.md section 3. Competitors are collected 3 at a time; a failed Competitor is skipped
and reported, fewer than 2 usable Competitors end the Run as `insufficient_data`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg

from rivalbite.analyze.prices import prices_from_snapshot
from rivalbite.analyze.theme_llm import generate_themes
from rivalbite.brief.build import build_brief
from rivalbite.collect.cache import SnapshotCache, StoredSnapshot, get_or_collect, normalize_url
from rivalbite.collect.snapshot import CollectError
from rivalbite.config import Settings
from rivalbite.diff.engine import diff_snapshots
from rivalbite.llm.groq import GroqError
from rivalbite.match.llm_match import match_menu
from rivalbite.models import (
    BasketPrice,
    ChangeLog,
    ReviewTheme,
    Snapshot,
    UnavailableCompetitor,
)
from rivalbite.olostep.client import OlostepError

log = logging.getLogger("rivalbite.runs")
CONCURRENCY = 3
RUN_TIMEOUT_SECONDS = 15 * 60
MIN_COMPETITORS = 2
VALID_TRANSITIONS = {
    "queued": {"running", "failed"},
    "running": {"completed", "failed", "insufficient_data"},
}


@dataclass
class RunContext:
    """Everything a background Run needs. Factories, because a Run outlives the request that started it."""

    settings: Settings
    connect: Callable[[], psycopg.Connection]
    olostep: Callable[[], AbstractAsyncContextManager[Any]]
    groq: Callable[[], AbstractAsyncContextManager[Any]]  # yields a JSON chat client, or None


def can_transition(current: str, new: str) -> bool:
    return new in VALID_TRANSITIONS.get(current, set())


def _set_status(conn: psycopg.Connection, run_id: int, status: str, message: str | None = None,
                credits_used: int | None = None) -> None:
    current = conn.execute("SELECT status FROM runs WHERE id = %s", (run_id,)).fetchone()[0]
    if not can_transition(current, status):
        raise ValueError(f"Run {run_id} cannot go from {current} to {status}")
    finished = status in {"completed", "failed", "insufficient_data"}
    conn.execute(
        "UPDATE runs SET status = %s, message = %s, credits_used = %s, "
        "finished_at = CASE WHEN %s THEN now() ELSE finished_at END WHERE id = %s",
        (status, message, credits_used, finished, run_id),
    )


def mark_stale_runs(conn: psycopg.Connection) -> int:
    """After a restart, Runs left queued or running can never finish: mark them failed."""
    cur = conn.execute(
        "UPDATE runs SET status = 'failed', message = 'The server restarted while this run was in progress.', "
        "finished_at = now() WHERE status IN ('queued', 'running')"
    )
    return cur.rowcount


async def execute_run(ctx: RunContext, run_id: int) -> None:
    conn = ctx.connect()
    try:
        await asyncio.wait_for(_execute(ctx, conn, run_id), timeout=RUN_TIMEOUT_SECONDS)
    except TimeoutError:
        log.error("Run %s timed out", run_id)
        _set_status(conn, run_id, "failed", "The run took too long and was stopped. Please try again.")
    except Exception:  # noqa: BLE001  any failure must end the Run cleanly, never leave it "running"
        log.exception("Run %s failed", run_id)
        try:
            _set_status(conn, run_id, "failed", "The run failed unexpectedly. Please try again.")
        except Exception:  # noqa: BLE001
            log.exception("Could not mark Run %s as failed", run_id)
    finally:
        conn.close()


async def _execute(ctx: RunContext, conn: psycopg.Connection, run_id: int) -> None:
    settings = ctx.settings
    business_id, name, own_url = conn.execute(
        "SELECT b.id, b.name, b.foodpanda_url FROM runs r JOIN businesses b ON b.id = r.business_id WHERE r.id = %s",
        (run_id,),
    ).fetchone()
    own_prices = [
        BasketPrice(basket_item_id=r[0], price_pkr=r[1], is_minimum=r[2], source=r[3])
        for r in conn.execute("SELECT basket_item_id, price_pkr, is_minimum, source FROM basket_prices WHERE business_id = %s",
                              (business_id,)).fetchall()
    ]
    competitors = conn.execute(
        "SELECT name, foodpanda_url FROM competitors WHERE business_id = %s AND included ORDER BY id", (business_id,)
    ).fetchall()
    _set_status(conn, run_id, "running")

    cache = SnapshotCache(conn)
    max_age = timedelta(hours=settings.snapshot_max_age_hours)
    now = datetime.now(UTC)

    async with ctx.olostep() as olostep, ctx.groq() as groq:
        credits_before = await _credits(olostep)
        gate = asyncio.Semaphore(CONCURRENCY)

        def progress(competitor: str, status: str, error: str | None = None) -> None:
            conn.execute("UPDATE run_progress SET status = %s, error = %s WHERE run_id = %s AND competitor_name = %s",
                         (status, error, run_id, competitor))

        async def collect(label: str, url: str, record: bool) -> StoredSnapshot | str:
            async with gate:
                if record:
                    progress(label, "scraping")
                try:
                    stored = await get_or_collect(cache, olostep, url, now=now, max_age=max_age)
                except (CollectError, OlostepError) as exc:
                    reason = str(exc)[:200]
                except Exception as exc:  # noqa: BLE001
                    log.exception("Collecting %s failed", url)
                    reason = f"unexpected error ({type(exc).__name__})"
                else:
                    if record:
                        progress(label, "done")
                    return stored
                if record:
                    progress(label, "failed", reason)
                return reason

        tasks = [collect(n, u, True) for n, u in competitors]
        if own_url:
            tasks.append(collect("", own_url, False))
        results = await asyncio.gather(*tasks)
        own_result = results.pop() if own_url else None
        own_stored = own_result if isinstance(own_result, StoredSnapshot) else None

        rivals_stored: list[StoredSnapshot] = []
        unavailable: list[UnavailableCompetitor] = []
        for (comp_name, _), result in zip(competitors, results, strict=True):
            if isinstance(result, StoredSnapshot):
                rivals_stored.append(result)
            else:
                unavailable.append(UnavailableCompetitor(name=comp_name, reason=result))
        for stored, role in [*((s, "competitor") for s in rivals_stored), *([(own_stored, "own")] if own_stored else [])]:
            conn.execute("INSERT INTO run_snapshots (run_id, snapshot_id, role) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                         (run_id, stored.id, role))

        credits_used = await _credits_spent(olostep, credits_before)
        if len(rivals_stored) < MIN_COMPETITORS:
            _set_status(conn, run_id, "insufficient_data",
                        f"Only {len(rivals_stored)} of {len(competitors)} competitors could be collected; "
                        f"at least {MIN_COMPETITORS} are needed.", credits_used)
            return

        groq_ok = groq is not None
        rivals = [s.collected.snapshot for s in rivals_stored]
        own_snapshot = own_stored.collected.snapshot if own_stored else None

        async def matched(snap: Snapshot) -> Snapshot:
            nonlocal groq_ok
            try:
                return await match_menu(groq if groq_ok else None, snap, model=settings.groq_match_model)
            except GroqError:
                groq_ok = False
                return await match_menu(None, snap)

        async def themes_for(snap: Snapshot) -> list[ReviewTheme]:
            nonlocal groq_ok
            if not groq_ok:
                return []
            try:
                return await generate_themes(groq, snap.restaurant, snap.source_url.rstrip("/") + "/reviews",
                                             snap.reviews, model=settings.groq_model)
            except GroqError:
                groq_ok = False
                return []

        # Matching and themes are independent per restaurant, so run them side by side.
        everyone = [*rivals, *([own_snapshot] if own_snapshot else [])]
        rivals_matched, *theme_lists = await asyncio.gather(
            asyncio.gather(*(matched(s) for s in rivals)), *(themes_for(s) for s in everyone)
        )
        rivals_matched = list(rivals_matched)
        if not own_prices and own_snapshot:
            own_prices = await _derive_own_prices(conn, business_id, await matched(own_snapshot))
        rival_themes = [t for ts in theme_lists[: len(rivals)] for t in ts]
        own_themes = theme_lists[len(rivals)] if own_snapshot else []
        change_log = await _change_log(conn, business_id, run_id, rivals)

        brief = await build_brief(
            run_id=run_id, own_name=name, own_prices=own_prices, own_snapshot=own_snapshot, own_themes=own_themes,
            rivals=rivals_matched, rival_themes=rival_themes, unavailable=unavailable, change_log=change_log,
            groq=groq if groq_ok else None, model=settings.groq_model, now=now,
        )
        credits_used = await _credits_spent(olostep, credits_before)

    if brief is None:
        _set_status(conn, run_id, "insufficient_data",
                    "Not enough comparable data to recommend an action. Add prices to your Basket or more competitors.",
                    credits_used)
        return
    conn.execute("INSERT INTO action_briefs (run_id, brief) VALUES (%s, %s::jsonb)", (run_id, brief.model_dump_json()))
    _set_status(conn, run_id, "completed", None, credits_used)


async def _derive_own_prices(conn: psycopg.Connection, business_id: int, own_matched: Snapshot) -> list[BasketPrice]:
    """No saved prices yet: read them from the Owner's own menu and keep them, so the next Run and the editor see them."""
    prices = prices_from_snapshot(own_matched)
    for price in prices:
        conn.execute(
            "INSERT INTO basket_prices (business_id, basket_item_id, price_pkr, is_minimum, source) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (business_id, price.basket_item_id, price.price_pkr, price.is_minimum, price.source.value),
        )
    return prices


async def _change_log(conn: psycopg.Connection, business_id: int, run_id: int, current: list[Snapshot]) -> ChangeLog | None:
    """Compare this Run's rival Snapshots with the previous completed Run's. Rules-only matching, no LLM."""
    row = conn.execute("SELECT id FROM runs WHERE business_id = %s AND status = 'completed' AND id < %s "
                       "ORDER BY id DESC LIMIT 1", (business_id, run_id)).fetchone()
    if row is None:
        return None
    previous = {
        normalize_url(d["source_url"]): Snapshot.model_validate(d)
        for (d,) in conn.execute("SELECT s.data FROM run_snapshots rs JOIN snapshots s ON s.id = rs.snapshot_id "
                                 "WHERE rs.run_id = %s AND rs.role = 'competitor'", (row[0],)).fetchall()
    }
    changes = []
    for snap in current:
        before = previous.get(normalize_url(snap.source_url))
        if before is not None:
            changes += diff_snapshots(await match_menu(None, before), await match_menu(None, snap))
    return ChangeLog(previous_run_id=row[0], changes=changes)


async def _credits(olostep: Any) -> int | None:
    for attempt in range(3):
        try:
            return await olostep.credits()
        except AttributeError:
            return None
        except OlostepError:
            await asyncio.sleep(1.0 * (attempt + 1))
    return None


async def _credits_spent(olostep: Any, before: int | None) -> int | None:
    after = await _credits(olostep)
    return None if before is None or after is None else max(before - after, 0)
