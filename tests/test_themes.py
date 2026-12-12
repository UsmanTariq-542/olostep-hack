import unittest

from rivalbite.analyze.themes import build_review_themes
from rivalbite.models import Review


class ThemeTests(unittest.TestCase):
    def test_counts_only_distinct_valid_indices_and_preserves_evidence(self):
        reviews = [Review(text=text) for text in (
            "khana thanda tha", "delivery late thi", "Cold fries", "Great", "Thanks"
        )]
        themes = build_review_themes("Example", "https://example.com/reviews", reviews, [
            {"label": "Cold food", "review_indices": [0, 0, 2, 20, -1, True, "1"], "count": 99},
            {"label": "Late delivery", "review_indices": [1]},
        ])
        self.assertEqual(len(themes), 1)
        self.assertEqual(themes[0].count, 2)
        self.assertEqual([quote.text for quote in themes[0].quotes], ["khana thanda tha", "Cold fries"])
        self.assertEqual(themes[0].quotes[0].source_url, "https://example.com/reviews")

    def test_short_review_batches_have_no_themes(self):
        self.assertEqual(build_review_themes("Example", "https://example.com", [Review(text="Hi")], []), [])
