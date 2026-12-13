"""Reference data, Businesses and Basket prices."""
from __future__ import annotations

from urllib.parse import urlsplit

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from rivalbite.api.deps import current_owner_id, get_db, get_olostep, get_settings
from rivalbite.collect.cache import SnapshotCache, get_or_collect
from rivalbite.collect.discovery import canonical_restaurant_url
from rivalbite.collect.snapshot import CollectError, menu_items_from_extract
from rivalbite.config import Settings
from rivalbite.data.basket import BASKET, BASKET_IDS
from rivalbite.data.service_areas import AREAS_BY_ID, SERVICE_AREAS
from rivalbite.match.rules import match_basket_item
from rivalbite.models import (
    BasketItem,
    BasketPrice,
    BasketPricesIn,
    Business,
    BusinessIn,
    MenuItem,
    PriceSource,
    ServiceArea,
)
from rivalbite.olostep.client import OlostepClient, OlostepError
from rivalbite.olostep.schemas import MENU_SCHEMA

router = APIRouter()
MAX_PRICE_PKR = 1_000_000
_COLUMNS = "id, name, website, foodpanda_url, service_area_id"


def load_business(conn: psycopg.Connection, owner_id: int, business_id: int) -> Business:
    """The Owner's Business or 404. Every route that touches a Business goes through this."""
    row = conn.execute(f"SELECT {_COLUMNS} FROM businesses WHERE id = %s AND owner_id = %s", (business_id, owner_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Business not found")
    return Business(id=row[0], name=row[1], website=row[2], foodpanda_url=row[3], service_area_id=row[4])


@router.get("/service-areas", response_model=list[ServiceArea])
def service_areas(_: int = Depends(current_owner_id)):
    return SERVICE_AREAS


@router.get("/basket", response_model=list[BasketItem])
def basket(_: int = Depends(current_owner_id)):
    return BASKET


def _checked(body: BusinessIn) -> tuple[str, str | None, str | None]:
    """Validated (name, website, foodpanda_url) for creating or editing a Business."""
    if body.service_area_id not in AREAS_BY_ID:
        raise HTTPException(422, "Unknown service area")
    if not body.name.strip():
        raise HTTPException(422, "Business name is required")
    foodpanda_url = None
    if body.foodpanda_url and body.foodpanda_url.strip():
        foodpanda_url = canonical_restaurant_url(body.foodpanda_url)
        if foodpanda_url is None:
            raise HTTPException(422, "The Foodpanda link must be a restaurant page, like foodpanda.pk/restaurant/xxxx/name")
    website = (body.website or "").strip() or None
    if website and urlsplit(website).scheme not in {"http", "https"}:
        raise HTTPException(422, "The website must start with http:// or https://")
    return body.name.strip(), website, foodpanda_url


@router.post("/businesses", response_model=Business)
def create_business(body: BusinessIn, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    name, website, foodpanda_url = _checked(body)
    row = conn.execute(
        "INSERT INTO businesses (owner_id, name, website, foodpanda_url, service_area_id) "
        f"VALUES (%s, %s, %s, %s, %s) RETURNING {_COLUMNS}",
        (owner_id, name, website, foodpanda_url, body.service_area_id),
    ).fetchone()
    return Business(id=row[0], name=row[1], website=row[2], foodpanda_url=row[3], service_area_id=row[4])


@router.put("/businesses/{business_id}", response_model=Business)
def update_business(
    business_id: int, body: BusinessIn,
    owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db),
):
    """Edit a Business, e.g. add a Foodpanda page after starting with only a website.

    Prices that were read from the old menu are dropped when the Foodpanda link changes, so the next Run reads
    them again from the new one. Prices the Owner typed in are kept. The Competitor Set is also dropped when the
    Foodpanda link or Service Area changes, because the rivals are found from that restaurant and area.
    """
    current = load_business(conn, owner_id, business_id)
    name, website, foodpanda_url = _checked(body)
    with conn.transaction():
        row = conn.execute(
            "UPDATE businesses SET name = %s, website = %s, foodpanda_url = %s, service_area_id = %s "
            f"WHERE id = %s AND owner_id = %s RETURNING {_COLUMNS}",
            (name, website, foodpanda_url, body.service_area_id, business_id, owner_id),
        ).fetchone()
        if foodpanda_url != current.foodpanda_url:
            conn.execute("DELETE FROM basket_prices WHERE business_id = %s AND source <> 'manual'", (business_id,))
        if foodpanda_url != current.foodpanda_url or body.service_area_id != current.service_area_id:
            # A different restaurant or area means different rivals: drop the old Competitor Set so it is found again.
            conn.execute("DELETE FROM competitors WHERE business_id = %s", (business_id,))
    return Business(id=row[0], name=row[1], website=row[2], foodpanda_url=row[3], service_area_id=row[4])


@router.get("/businesses", response_model=list[Business])
def list_businesses(owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    rows = conn.execute(f"SELECT {_COLUMNS} FROM businesses WHERE owner_id = %s ORDER BY id", (owner_id,)).fetchall()
    return [Business(id=r[0], name=r[1], website=r[2], foodpanda_url=r[3], service_area_id=r[4]) for r in rows]


@router.get("/businesses/{business_id}", response_model=Business)
def get_business(business_id: int, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    return load_business(conn, owner_id, business_id)


def _stored_prices(conn: psycopg.Connection, business_id: int) -> list[BasketPrice]:
    rows = conn.execute(
        "SELECT basket_item_id, price_pkr, source, is_minimum FROM basket_prices WHERE business_id = %s ORDER BY basket_item_id",
        (business_id,),
    ).fetchall()
    return [BasketPrice(basket_item_id=r[0], price_pkr=r[1], source=r[2], is_minimum=r[3]) for r in rows]


@router.get("/businesses/{business_id}/basket-prices", response_model=list[BasketPrice])
def get_basket_prices(business_id: int, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    load_business(conn, owner_id, business_id)
    return _stored_prices(conn, business_id)


@router.put("/businesses/{business_id}/basket-prices", response_model=list[BasketPrice])
def put_basket_prices(
    business_id: int, body: BasketPricesIn,
    owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db),
):
    """Replace the stored prices. Blank prices are simply not stored (every Basket Item is optional)."""
    load_business(conn, owner_id, business_id)
    entered = [p for p in body.prices if p.price_pkr is not None]
    for p in body.prices:
        if p.basket_item_id not in BASKET_IDS:
            raise HTTPException(422, f"Unknown Basket Item: {p.basket_item_id}")
    if any(not 0 < p.price_pkr <= MAX_PRICE_PKR for p in entered):
        raise HTTPException(422, f"Prices must be whole numbers between 1 and {MAX_PRICE_PKR:,}")
    with conn.transaction():
        conn.execute("DELETE FROM basket_prices WHERE business_id = %s", (business_id,))
        for p in {p.basket_item_id: p for p in entered}.values():
            conn.execute(
                "INSERT INTO basket_prices (business_id, basket_item_id, price_pkr, is_minimum, source) VALUES (%s, %s, %s, %s, %s)",
                (business_id, p.basket_item_id, p.price_pkr, p.is_minimum, p.source.value),
            )
    return _stored_prices(conn, business_id)


def prices_from_menu(items: list[MenuItem], source: PriceSource) -> list[BasketPrice]:
    """One BasketPrice per Basket Item: the cheapest matching menu item, or a blank (null) price."""
    best: dict[str, MenuItem] = {}
    for item in items:
        basket_id = match_basket_item(item)
        if basket_id and item.price_pkr and (basket_id not in best or item.price_pkr < best[basket_id].price_pkr):
            best[basket_id] = item
    return [
        BasketPrice(basket_item_id=b.id, price_pkr=best[b.id].price_pkr, source=source, is_minimum=best[b.id].is_minimum)
        if b.id in best else BasketPrice(basket_item_id=b.id, price_pkr=None, source=PriceSource.manual)
        for b in BASKET
    ]


@router.post("/businesses/{business_id}/own-menu/extract", response_model=list[BasketPrice])
async def extract_own_menu(
    business_id: int,
    owner_id: int = Depends(current_owner_id),
    conn: psycopg.Connection = Depends(get_db),
    olostep: OlostepClient = Depends(get_olostep),
    settings: Settings = Depends(get_settings),
):
    """Best-effort Basket prices from the Owner's Foodpanda page or website. Unknown prices are null."""
    from datetime import timedelta

    business = load_business(conn, owner_id, business_id)
    items: list[MenuItem] = []
    source = PriceSource.manual
    try:
        if business.foodpanda_url:
            stored = await get_or_collect(
                SnapshotCache(conn), olostep, business.foodpanda_url,
                max_age=timedelta(hours=settings.snapshot_max_age_hours),
            )
            items, source = stored.collected.snapshot.menu_items, PriceSource.foodpanda
        elif business.website:
            urls = await olostep.map(business.website, search_query="menu", top_n=30)
            page = next((u for u in urls if "menu" in u.lower()), None) or next((u for u in urls if "order" in u.lower()), None)
            result = await olostep.scrape(page or business.website, schema=MENU_SCHEMA)
            items = menu_items_from_extract((result.json_content or {}).get("menu_items"))
            source = PriceSource.website
    except CollectError:
        items = []  # nothing usable: the Owner fills the form in by hand
    except OlostepError as exc:
        raise HTTPException(502, str(exc)) from exc
    return prices_from_menu(items, source)
