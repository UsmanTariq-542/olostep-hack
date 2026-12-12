"""Create the demo Owner and the Eastern Oven example Business from fixtures.

Usage: uv run python -m rivalbite.seed   (DEMO_PASSWORD env var sets the demo password)
Safe to run twice. The Business is a stand-in example, not affiliated with the project.
"""
from __future__ import annotations

import asyncio
import os

import psycopg

from rivalbite.api.deps import DEMO_EMAIL
from rivalbite.api.setup import prices_from_menu
from rivalbite.auth.security import hash_password
from rivalbite.collect.snapshot import collect_restaurant
from rivalbite.config import Settings
from rivalbite.db.connection import connect
from rivalbite.models import PriceSource
from rivalbite.olostep.fixtures_client import FixturesOlostep

EASTERN_OVEN = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"
COMPETITORS = [
    ("Caprinos Johar Town", "https://foodpanda.pk/restaurant/v70a/caprinos-johar-town"),
    ("Papa Johns Johar Town", "https://foodpanda.pk/restaurant/u3bx/papa-johns-johar-town"),
    ("Delish Pizza Bar Johar Town", "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town"),
]


async def seed_demo(conn: psycopg.Connection, password: str, fixtures: FixturesOlostep | None = None) -> int:
    """Returns the demo Business id."""
    owner_id = conn.execute(
        "INSERT INTO owners (email, password_hash) VALUES (%s, %s) "
        "ON CONFLICT (email) DO UPDATE SET password_hash = EXCLUDED.password_hash RETURNING id",
        (DEMO_EMAIL, hash_password(password)),
    ).fetchone()[0]
    row = conn.execute("SELECT id FROM businesses WHERE owner_id = %s AND name = 'Eastern Oven'", (owner_id,)).fetchone()
    if row:
        return row[0]
    business_id = conn.execute(
        "INSERT INTO businesses (owner_id, name, foodpanda_url, service_area_id) "
        "VALUES (%s, 'Eastern Oven', %s, 'johar-town') RETURNING id",
        (owner_id, EASTERN_OVEN),
    ).fetchone()[0]
    menu = (await collect_restaurant(fixtures or FixturesOlostep(), EASTERN_OVEN, retry_delay=0)).snapshot.menu_items
    for price in prices_from_menu(menu, PriceSource.foodpanda):
        if price.price_pkr:
            conn.execute(
                "INSERT INTO basket_prices (business_id, basket_item_id, price_pkr, is_minimum, source) "
                "VALUES (%s, %s, %s, %s, %s)",
                (business_id, price.basket_item_id, price.price_pkr, price.is_minimum, price.source.value),
            )
    for name, url in COMPETITORS:
        conn.execute(
            "INSERT INTO competitors (business_id, name, foodpanda_url, similarity_reason) VALUES (%s, %s, %s, 'Demo set')",
            (business_id, name, url),
        )
    return business_id


def main() -> int:
    password = os.environ.get("DEMO_PASSWORD", "rivalbite-demo")
    with connect(Settings.from_env()) as conn:
        business_id = asyncio.run(seed_demo(conn, password))
    print(f"Demo account ready: {DEMO_EMAIL} / {password}  (business id {business_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
