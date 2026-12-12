import json
from pathlib import Path

from rivalbite.analyze.theme_llm import MAX_CHARS, MAX_REVIEWS, generate_themes
from rivalbite.collect.snapshot import _reviews
from rivalbite.models import Review

FIX = Path(__file__).parent / "fixtures"
URL = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town/reviews"


class FakeGroq:
    def __init__(self, reply):
        self.reply = reply
        self.calls: list[dict] = []

    async def json_chat(self, system, user, *, model=None):
        self.calls.append(json.loads(user))
        return self.reply


def reviews(*texts):
    return [Review(text=t) for t in texts]


async def test_themes_are_built_from_indices_with_original_quotes():
    revs = reviews("khana thanda tha", "delivery late thi", "Cold fries", "Great", "Thanks", "rider was very late")
    groq = FakeGroq({"themes": [{"label": "cold food", "review_indices": [0, 2]},
                                {"label": "late delivery", "review_indices": [1, 5]}]})
    themes = await generate_themes(groq, "Delish", URL, revs)
    assert {t.theme: t.count for t in themes} == {"cold food": 2, "late delivery": 2}
    cold = next(t for t in themes if t.theme == "cold food")
    assert [q.text for q in cold.quotes] == ["khana thanda tha", "Cold fries"] and cold.quotes[0].source_url == URL
    assert all(t.restaurant == "Delish" for t in themes)


async def test_fewer_than_five_reviews_skips_the_llm():
    groq = FakeGroq({"themes": []})
    assert await generate_themes(groq, "R", URL, reviews("a", "b", "c", "d")) == []
    assert groq.calls == []


async def test_long_reviews_are_truncated_in_the_prompt_but_not_in_quotes():
    long = "late " * 100
    revs = reviews(long, long + "x", "ok", "ok", "ok")
    groq = FakeGroq({"themes": [{"label": "late delivery", "review_indices": [0, 1]}]})
    themes = await generate_themes(groq, "R", URL, revs)
    assert len(groq.calls[0]["reviews"][0]["text"]) == MAX_CHARS
    assert themes[0].quotes[0].text == long


async def test_only_the_first_reviews_are_sent():
    revs = reviews(*[f"review {i}" for i in range(50)])
    groq = FakeGroq({"themes": [{"label": "x", "review_indices": [40, 45]}]})  # beyond what was sent: invalid
    assert await generate_themes(groq, "R", URL, revs) == []
    assert len(groq.calls[0]["reviews"]) == MAX_REVIEWS


async def test_garbled_reply_gives_no_themes():
    for bad in ({"themes": "late delivery"}, {}, {"themes": [{"label": 5}]}):
        assert await generate_themes(FakeGroq(bad), "R", URL, reviews(*["x"] * 6)) == []


async def test_real_reviews_fixture_goes_through():
    raw = json.loads(json.loads((FIX / "delish-pizza-bar.reviews.json").read_text(encoding="utf-8"))["response"]["result"]["json_content"])
    revs = _reviews(raw["reviews"])
    groq = FakeGroq({"themes": [{"label": "Late delivery", "review_indices": [0, 1, 2]}]})
    themes = await generate_themes(groq, "Delish", URL, revs)
    assert themes[0].count == 3 and len(groq.calls[0]["reviews"]) == min(len(revs), MAX_REVIEWS)
