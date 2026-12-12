import unittest

from rivalbite.match.rules import match_basket_item
from rivalbite.models import MenuItem


class BasketRulesTests(unittest.TestCase):
    def test_obvious_matches(self):
        examples = (
            (MenuItem(name="Zinger Burger"), "zinger_burger"),
            (MenuItem(name="Large 13 inch pizza"), "pizza_large"),
            (MenuItem(name="Small pizza"), "pizza_small"),
            (MenuItem(name="Chicken Fajita Pizza", size="10 inch"), "pizza_medium"),
            (MenuItem(name="BBQ Wings", size="6 Pcs"), "wings"),
            (MenuItem(name="Plain Fries"), "fries"),
            (MenuItem(name="Pepsi", size="1.5 L"), "drink_1_5l"),
        )
        for item, expected in examples:
            with self.subTest(item=item):
                self.assertEqual(match_basket_item(item), expected)

    def test_uncertain_sizes_and_bundles_stay_unmatched(self):
        for item in (
            MenuItem(name="Los Pollos", category="Classic Toppings"),
            MenuItem(name="Small or Large Pizza"),
            MenuItem(name="Small Pizza Deal", size="Small"),
            MenuItem(name="Plain Roasted Chicken Wings", size="6 or 10 pieces"),
            MenuItem(name="Loaded Fries"),
        ):
            with self.subTest(item=item):
                self.assertIsNone(match_basket_item(item))
