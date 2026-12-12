"""Live Groq checks on real captured data. Uses free-tier tokens. Run: uv run pytest -m live -s tests/test_live_groq.py"""
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from dotenv import load_dotenv

from rivalbite.analyze.theme_llm import generate_themes
from rivalbite.collect.snapshot import _reviews, menu_items_from_extract
from rivalbite.llm.groq import GroqClient
from rivalbite.match.llm_match import match_menu
from rivalbite.models import Snapshot

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
KEY = os.environ.get("GROQ_API_KEY")
pytestmark = [pytest.mark.live, pytest.mark.skipif(not KEY, reason="GROQ_API_KEY not set")]
FIX = Path(__file__).parent / "fixtures"


def capture(name):
    return json.loads(json.loads((FIX / name).read_text(encoding="utf-8"))["response"]["result"]["json_content"])


async def test_match_a_real_menu():
    raw = capture("caprinos.menu.json")
    snap = Snapshot(restaurant="Caprinos", source_url="u", fetched_at=datetime.now(UTC), menu_items=menu_items_from_extract(raw["menu_items"]))
    async with GroqClient(KEY, os.environ.get("GROQ_MATCH_MODEL", "openai/gpt-oss-20b")) as groq:
        out = await match_menu(groq, snap)
    matched = [(i.name, i.size, i.price_pkr, i.basket_item_id) for i in out.menu_items if i.basket_item_id]
    print(f"\n{len(matched)} of {len(out.menu_items)} items matched")
    for row in matched:
        print("  ", row)
    assert matched


async def test_themes_for_real_reviews():
    reviews = _reviews(capture("delish-pizza-bar.reviews.json")["reviews"])
    async with GroqClient(KEY, os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")) as groq:
        themes = await generate_themes(groq, "Delish", "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town/reviews", reviews)
    print(f"\n{len(reviews)} reviews -> {len(themes)} themes")
    for t in themes:
        print(f"   {t.theme} x{t.count}: {t.quotes[0].text[:90]!r}")
    assert all(t.count >= 2 and t.quotes for t in themes)
