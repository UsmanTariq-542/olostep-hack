"""Competitor discovery and the Owner-edited Competitor Set."""
from __future__ import annotations

from datetime import timedelta

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from rivalbite.api.deps import current_owner_id, get_db, get_olostep, get_settings
from rivalbite.api.setup import load_business
from rivalbite.collect.cache import SnapshotCache, get_or_collect
from rivalbite.collect.cuisine import infer_cuisine
from rivalbite.collect.discovery import canonical_restaurant_url, discover_competitors, name_from_url
from rivalbite.config import Settings
from rivalbite.models import Competitor, CompetitorSetIn
from rivalbite.olostep.client import OlostepClient, OlostepError

router = APIRouter()


def _stored(conn: psycopg.Connection, business_id: int) -> list[Competitor]:
    rows = conn.execute(
        "SELECT id, name, foodpanda_url, included, similarity_reason FROM competitors WHERE business_id = %s ORDER BY id",
        (business_id,),
    ).fetchall()
    return [Competitor(id=r[0], name=r[1], foodpanda_url=r[2], included=r[3], similarity_reason=r[4]) for r in rows]


@router.post("/businesses/{business_id}/competitors/discover", response_model=list[Competitor])
async def discover(
    business_id: int,
    owner_id: int = Depends(current_owner_id),
    conn: psycopg.Connection = Depends(get_db),
    olostep: OlostepClient = Depends(get_olostep),
    settings: Settings = Depends(get_settings),
):
    business = load_business(conn, owner_id, business_id)
    cuisine = await _cuisine_of(conn, olostep, business, settings)
    try:
        return await discover_competitors(olostep, business, limit=settings.default_competitors, cuisine=cuisine)
    except OlostepError as exc:
        raise HTTPException(502, str(exc)) from exc


async def _cuisine_of(conn, olostep, business, settings) -> str:
    """The Business's main food category, read from its own Foodpanda menu (cached, so the Run reuses it)."""
    items = []
    if business.foodpanda_url:
        try:
            stored = await get_or_collect(SnapshotCache(conn), olostep, business.foodpanda_url,
                                          max_age=timedelta(hours=settings.snapshot_max_age_hours))
            items = stored.collected.snapshot.menu_items
        except Exception:  # noqa: BLE001  a failed read only means a less specific search
            items = []
    return infer_cuisine(items, business.name)


@router.get("/businesses/{business_id}/competitors", response_model=list[Competitor])
def get_competitors(business_id: int, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    load_business(conn, owner_id, business_id)
    return _stored(conn, business_id)


@router.put("/businesses/{business_id}/competitors", response_model=list[Competitor])
def put_competitors(
    business_id: int, body: CompetitorSetIn,
    owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db),
):
    """Replace the Competitor Set. Each entry must be a Foodpanda restaurant page."""
    load_business(conn, owner_id, business_id)
    clean: list[tuple[str, Competitor]] = []
    for c in body.competitors:
        url = canonical_restaurant_url(c.foodpanda_url)
        if url is None:
            raise HTTPException(422, "Each competitor must be a Foodpanda restaurant URL, like foodpanda.pk/restaurant/xxxx/name")
        clean.append((url, c))
    if len({u for u, _ in clean}) != len(clean):
        raise HTTPException(422, "The same restaurant was added twice")
    with conn.transaction():
        conn.execute("DELETE FROM competitors WHERE business_id = %s", (business_id,))
        for url, c in clean:
            conn.execute(
                "INSERT INTO competitors (business_id, name, foodpanda_url, included, similarity_reason) VALUES (%s, %s, %s, %s, %s)",
                (business_id, c.name.strip() or name_from_url(url), url, c.included, c.similarity_reason),
            )
    return _stored(conn, business_id)
