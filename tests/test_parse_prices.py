import unittest

from rivalbite.parse.prices import parse_deal, parse_price


class PriceTests(unittest.TestCase):
    def test_fixture_formats(self):
        cases = {
            "1,212": (1212, False),
            "Rs. 600": (600, False),
            "Rs 1,099": (1099, False),
            "From Rs. 649": (649, True),
            "Rs. 649.00": (649, False),
            "Free": (None, False),
            "1,21": (None, False),
            "From Rs.": (None, False),
            "1.5 L": (None, False),
            None: (None, False),
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(parse_price(raw), expected)

    def test_deal_prices_ignore_quantities(self):
        deal = parse_deal("Deal 1: Large 13 inch pizza with 1 liter drink — Rs. 1,450 (was Rs. 2,900)")
        self.assertEqual((deal.price_pkr, deal.was_price_pkr), (1450, 2900))

    def test_deal_keeps_text_and_rounds_fractional_rupees(self):
        text = "Deal 3: 1 small pizza with 345 ml drink — Rs. 649.00 (was Rs. 865.33)"
        deal = parse_deal(text)
        self.assertEqual((deal.text, deal.price_pkr, deal.was_price_pkr), (text, 649, 865))

    def test_deal_without_price(self):
        deal = parse_deal("Up to 50% off on selected items")
        self.assertIsNone(deal.price_pkr)
        self.assertIsNone(deal.was_price_pkr)
