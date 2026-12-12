"""Cuisine guess and Olostep Answers based competitor discovery (all offline)."""
import pytest

from rivalbite.collect.cuisine import infer_cuisine
from rivalbite.collect.discovery import answer_task, competitors_from_answer, discover_competitors
from rivalbite.collect.snapshot import menu_items_from_extract
from rivalbite.models import Business, MenuItem, ReviewTheme  # noqa: F401
from rivalbite.olostep.client import SearchLink

BIZ = Business(id=1, name="Smash House", foodpanda_url="https://foodpanda.pk/restaurant/aaaa/smash-house", service_area_id="johar-town")


def items(*names):
    return [MenuItem(name=n, price_pkr=500) for n in names]


def test_cuisine_is_the_most_common_category():
    assert infer_cuisine(items("Zinger Burger", "Beef Burger", "Smash Burger", "Pizza", "Fries")) == "burgers"
    assert infer_cuisine(items("Chicken Biryani", "Karahi", "Seekh Kebab", "Burger")) == "desi and BBQ"
    assert infer_cuisine(items("Chicken Tikka", "BBQ Sizzler", "Zinger Burger", "Beef Burger")) == "burgers"
    assert infer_cuisine([], "Pizza Max") == "pizza"
    assert infer_cuisine([], "Mystery Place") == "fast food"


def test_real_menus_get_a_sensible_cuisine():
    import json
    from pathlib import Path
    fx = Path(__file__).parent / "fixtures"
    for name, expected in [("caprinos", "pizza"), ("delish-pizza-bar", "pizza"), ("papa-johns", "pizza"), ("eastern-oven", "pizza")]:
        raw = json.loads(json.loads((fx / f"{name}.menu.json").read_text(encoding="utf-8"))["response"]["result"]["json_content"])
        got = infer_cuisine(menu_items_from_extract(raw["menu_items"]))
        assert got == expected, name


def test_answer_task_names_the_cuisine_the_area_and_excludes_the_owner():
    task = answer_task(BIZ, "burgers", 4)
    assert "burgers" in task and "Johar Town" in task and "Smash House" in task and "foodpanda.pk" in task


def test_answer_results_are_cleaned_and_filtered():
    data = {"competitors": [
        {"name": "Rival A", "foodpanda_url": "https://www.foodpanda.pk/restaurant/bbbb/rival-a/reviews?srsltid=x", "area": "Johar Town, Lahore", "reason": "4.5 rating"},
        {"name": "Smash House", "foodpanda_url": "https://foodpanda.pk/restaurant/aaaa/smash-house", "area": "x", "reason": ""},   # the Owner
        {"name": "Rival A again", "foodpanda_url": "https://foodpanda.pk/restaurant/bbbb/rival-a", "area": "", "reason": ""},         # duplicate
        {"name": "Not Foodpanda", "foodpanda_url": "https://example.com/restaurant/cccc/x", "area": "", "reason": ""},
        {"name": "", "foodpanda_url": "https://foodpanda.pk/restaurant/dddd/rival-d", "area": "", "reason": ""},
        "garbage",
    ]}
    found = competitors_from_answer(data, BIZ, "burgers", 4)
    assert [c.foodpanda_url for c in found] == ["https://foodpanda.pk/restaurant/bbbb/rival-a", "https://foodpanda.pk/restaurant/dddd/rival-d"]
    assert found[0].name == "Rival A" and found[1].name == "Rival D"
    assert found[0].similarity_reason == "Same-tier burgers rival in Johar Town, Lahore. 4.5 rating"
    assert found[1].similarity_reason.startswith("Same-tier burgers rival in Johar Town")


class Fake:
    def __init__(self, answer=None, fail=False):
        self._answer, self.fail, self.asked, self.searched = answer, fail, [], []

    async def answer(self, task, json_format):
        self.asked.append(task)
        if self.fail:
            raise RuntimeError("down")
        return self._answer

    async def search(self, query, *, limit=10, include_domains=None):
        self.searched.append(query)
        return [SearchLink(f"https://foodpanda.pk/restaurant/s{i}s{i}/place-{i}", "", "") for i in range(3)]


GOOD = {"competitors": [{"name": f"R{i}", "foodpanda_url": f"https://foodpanda.pk/restaurant/r{i}r{i}/rival-{i}", "area": "Johar Town", "reason": ""} for i in range(4)]}


async def test_discovery_uses_answers_when_it_returns_enough():
    fake = Fake(GOOD)
    found = await discover_competitors(fake, BIZ, limit=4, cuisine="burgers")
    assert [c.name for c in found] == ["R0", "R1", "R2", "R3"] and fake.searched == []


@pytest.mark.parametrize("fake", [Fake({"competitors": []}), Fake(fail=True)])
async def test_discovery_falls_back_to_search_for_the_same_category(fake):
    found = await discover_competitors(fake, BIZ, limit=4, cuisine="burgers")
    assert len(found) == 3 and fake.searched and all("burgers" in q for q in fake.searched)


async def test_without_a_cuisine_the_old_search_still_works():
    fake = Fake(GOOD)
    found = await discover_competitors(fake, BIZ, limit=4)
    assert len(found) == 3 and fake.asked == []
