"""Live smoke test: collects one real restaurant through Olostep. Costs credits.

Off by default. Run with:  uv run pytest -m live -s
"""
import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from rivalbite.collect.snapshot import collect_restaurant
from rivalbite.olostep.client import OlostepClient

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
KEY = os.environ.get("OLOSTEP_API_KEY")

pytestmark = [pytest.mark.live, pytest.mark.skipif(not KEY, reason="OLOSTEP_API_KEY not set")]

URL = "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town"


async def test_collects_one_real_restaurant():
    async with OlostepClient(KEY) as client:
        before = await client.credits()
        collected = await collect_restaurant(client, URL)
        after = await client.credits()

    snap = collected.snapshot
    print(
        f"\n{snap.restaurant}: rating={snap.rating} items={len(snap.menu_items)} "
        f"deals={len(snap.deals)} reviews={len(snap.reviews)} credits_used={before - after}"
    )
    assert len(snap.menu_items) >= 5
    assert any(item.price_pkr for item in snap.menu_items)
    assert snap.source_url == URL
    assert collected.menu_markdown
    assert before - after > 0
