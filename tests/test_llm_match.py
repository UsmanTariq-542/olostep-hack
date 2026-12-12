"""Basket matching: rules first, Groq for the rest. Groq is faked; menus are the real captures."""
import json
from datetime import UTC, datetime
from pathlib import Path

from rivalbite.collect.snapshot import menu_items_from_extract
from rivalbite.data.basket import BASKET
from rivalbite.match.llm_match import match_menu, match_with_llm
from rivalbite.models import MenuItem, Snapshot

FIX = Path(__file__).parent / "fixtures"


class FakeGroq:
    def __init__(self, matches=None):
        self.matches = matches or {}
        self.prompts: list[dict] = []

    async def json_chat(self, system, user, *, model=None):
        prompt = json.loads(user)
        self.prompts.append(prompt)
        return {"matches": {str(k): v for k, v in self.matches.items()} if not callable(self.matches) else self.matches(prompt)}


def snapshot_from(name: str) -> Snapshot:
    raw = json.loads(json.loads((FIX / name).read_text(encoding="utf-8"))["response"]["result"]["json_content"])
    return Snapshot(restaurant=raw["restaurant"], source_url="https://x.test", fetched_at=datetime.now(UTC),
                    menu_items=menu_items_from_extract(raw["menu_items"]))


async def test_obvious_items_are_matched_by_rule_without_calling_groq():
    snap = Snapshot(restaurant="R", source_url="u", fetched_at=datetime.now(UTC), menu_items=[
        MenuItem(name="Zinger Burger", price_pkr=500), MenuItem(name="French Fries", price_pkr=400)])
    groq = FakeGroq()
    out = await match_menu(groq, snap)
    assert [i.basket_item_id for i in out.menu_items] == ["zinger_burger", "fries"]
    assert groq.prompts == []


async def test_only_unmatched_priced_items_go_to_groq():
    snap = Snapshot(restaurant="R", source_url="u", fetched_at=datetime.now(UTC), menu_items=[
        MenuItem(name="Zinger Burger", price_pkr=500),
        MenuItem(name="Los Pollos", size="Medium 10 inch", category="Classic Toppings", price_pkr=1100),
        MenuItem(name="Mystery Item", price_pkr=None)])
    groq = FakeGroq({0: "pizza_medium"})
    out = await match_menu(groq, snap)
    assert [i["name"] for i in groq.prompts[0]["items"]] == ["Los Pollos"]
    assert [i.basket_item_id for i in out.menu_items] == ["zinger_burger", "pizza_medium", None]
    assert snap.menu_items[1].basket_item_id is None  # the input Snapshot is not modified


async def test_invalid_ids_and_indexes_are_ignored():
    items = [MenuItem(name="Los Pollos", price_pkr=900), MenuItem(name="Chef Special", price_pkr=700)]
    groq = FakeGroq({0: "not_a_real_item", 1: "fries", 7: "wings", "x": "fries"})
    assert await match_with_llm(groq, items) == {1: "fries"}


async def test_garbled_reply_gives_no_matches():
    class Odd:
        async def json_chat(self, *a, **k):
            return {"matches": ["pizza_small"]}

    assert await match_with_llm(Odd(), [MenuItem(name="X", price_pkr=1)]) == {}
    assert await match_with_llm(FakeGroq(), []) == {}


async def test_prompt_lists_the_basket_and_asks_for_null_when_unsure():
    groq = FakeGroq()
    await match_with_llm(groq, [MenuItem(name="Los Pollos", category="Classic Toppings", price_pkr=649)])
    assert {b["id"] for b in groq.prompts[0]["basket"]} == {b.id for b in BASKET}
    assert groq.prompts[0]["items"][0]["category"] == "Classic Toppings"


async def test_large_menus_are_sent_in_chunks():
    items = [MenuItem(name=f"Item {i}", price_pkr=100 + i) for i in range(120)]
    snap = Snapshot(restaurant="R", source_url="u", fetched_at=datetime.now(UTC), menu_items=items)
    groq = FakeGroq()
    await match_menu(groq, snap)
    assert [len(p["items"]) for p in groq.prompts] == [50, 50, 20]


async def test_real_menus_get_rule_matches_and_no_item_maps_twice():
    snap = snapshot_from("eastern-oven.menu.json")
    out = await match_menu(None, snap)  # rules only
    matched = {i.name: i.basket_item_id for i in out.menu_items if i.basket_item_id}
    assert matched.get("Zinger Burger") == "zinger_burger" and matched.get("French Fries") == "fries"
    assert all(len([1 for i in out.menu_items if i is it]) == 1 for it in out.menu_items)
    assert all(i.basket_item_id in {b.id for b in BASKET} for i in out.menu_items if i.basket_item_id)


async def test_pizza_sizes_must_be_written_in_the_data_and_agree_with_the_model():
    items = [
        MenuItem(name="Margherita", price_pkr=548),                              # no size anywhere
        MenuItem(name="Margherita", size="Medium 10 inch", price_pkr=1100),      # size written
        MenuItem(name="Fajita", size="Medium", price_pkr=1100),                  # model says large: disagrees
        MenuItem(name="Pepperoni Slice", price_pkr=250),
    ]
    groq = FakeGroq({0: "pizza_medium", 1: "pizza_medium", 2: "pizza_large", 3: "pizza_slice"})
    assert await match_with_llm(groq, items) == {1: "pizza_medium", 3: "pizza_slice"}
