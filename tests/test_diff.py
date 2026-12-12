import json
from pathlib import Path
import unittest

from rivalbite.diff.engine import diff_snapshots
from rivalbite.models import Deal, MenuItem, Snapshot
from rivalbite.parse.prices import parse_deal


def snapshot(*, price=None, rating=4.6, deals=()):
    items = [] if price is None else [
        MenuItem(name="Medium pizza", basket_item_id="pizza_medium", price_pkr=price)
    ]
    return Snapshot(
        restaurant="Example", source_url="https://foodpanda.pk/restaurant/abcd/example",
        fetched_at="2026-12-12T00:00:00Z", rating=rating, menu_items=items,
        deals=[Deal(text=text) for text in deals],
    )


class DiffTests(unittest.TestCase):
    def test_price_rating_and_deal_changes(self):
        before = snapshot(price=1290, deals=("Family Deal", "Old Deal"))
        after = snapshot(price=1190, rating=4.4, deals=("  FAMILY   DEAL ", "New Deal"))
        changes = {item.kind: item for item in diff_snapshots(before, after)}
        self.assertEqual(set(changes), {"price", "rating", "deal_added", "deal_removed"})
        self.assertEqual((changes["price"].before, changes["price"].after), ("1290", "1190"))
        self.assertEqual((changes["rating"].before, changes["rating"].after), ("4.6", "4.4"))
        self.assertEqual(changes["deal_added"].after, "New Deal")
        self.assertEqual(changes["deal_removed"].before, "Old Deal")

    def test_nothing_changed_or_unmatched(self):
        self.assertEqual(diff_snapshots(snapshot(price=500), snapshot(price=500)), [])
        self.assertEqual(diff_snapshots(snapshot(price=500), snapshot()), [])
        self.assertEqual(diff_snapshots(snapshot(), snapshot(price=500)), [])

    def test_minimum_and_exact_prices_are_not_compared(self):
        before = snapshot(price=500)
        before.menu_items[0].is_minimum = True
        self.assertEqual(diff_snapshots(before, snapshot(price=550)), [])

    def test_reused_capture_reports_no_changes_and_changed_variant_reports_real_difference(self):
        fixture = Path(__file__).parent / "fixtures" / "eastern-oven.menu.json"
        capture = json.loads(fixture.read_text(encoding="utf-8"))
        menu = json.loads(capture["response"]["result"]["json_content"])
        previous = snapshot()
        previous.deals = [parse_deal(text) for text in menu["deals"]]
        self.assertEqual(diff_snapshots(previous, previous.model_copy(deep=True)), [])
        current = previous.model_copy(deep=True)
        removed = current.deals.pop()
        changes = diff_snapshots(previous, current)
        self.assertEqual([(change.kind, change.before) for change in changes], [("deal_removed", removed.text)])
