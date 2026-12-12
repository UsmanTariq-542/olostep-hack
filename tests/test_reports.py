"""Per-competitor reports: strengths and opportunities, built from facts only."""
from datetime import UTC, datetime

from rivalbite.brief.build import build_brief
from rivalbite.brief.reports import build_reports
from rivalbite.models import BasketPrice, Deal, MenuItem, PriceSource, ReviewQuote, ReviewTheme, Snapshot

NOW = datetime(2026, 12, 13, tzinfo=UTC)


def snap(name, items=(), deals=(), rating=None, url=None):
    return Snapshot(restaurant=name, source_url=url or f"https://foodpanda.pk/restaurant/x/{name.lower()}", fetched_at=NOW, rating=rating,
                    menu_items=[MenuItem(name="i", price_pkr=p, basket_item_id=b) for b, p in items], deals=[Deal(text=t) for t in deals])


def theme(restaurant, label, count, sentiment):
    return ReviewTheme(restaurant=restaurant, theme=label, count=count, sentiment=sentiment,
                       quotes=[ReviewQuote(text="verbatim review", source_url=f"https://foodpanda.pk/{restaurant}/reviews")] * 2)


OWN = [BasketPrice(basket_item_id="fries", price_pkr=400, source=PriceSource.manual)]


def test_each_competitor_gets_its_own_strengths_and_opportunities():
    a = snap("Alpha", [("fries", 300)], deals=["Buy 1 Get 1 free"], rating=4.6)
    b = snap("Beta", [("fries", 520)], rating=3.8)
    own = snap("Me", rating=4.2)
    themes = [theme("Alpha", "tasty food", 5, "praise"), theme("Alpha", "late delivery", 3, "complaint"),
              theme("Beta", "cold food", 4, "complaint")]
    ra, rb = build_reports([a, b], "Me", OWN, own, themes)
    assert ra.name == "Alpha" and rb.name == "Beta"
    sa = [p.text for p in ra.strengths]
    assert any("tasty food (5 of 0" in t or "tasty food" in t for t in sa)
    assert any("Cheaper than you on" in t and "Rs. 300" in t and "Rs. 400" in t for t in sa)
    assert any("buy-one-get-one" in t for t in sa) and any("rating 4.6 against your 4.2" in t for t in sa)
    assert [p.text for p in ra.opportunities][0].startswith("Customers complain about: late delivery")
    ob = [p.text for p in rb.opportunities]
    assert any("cold food" in t for t in ob) and any("Pricier than you on" in t and "Rs. 520" in t for t in ob)
    assert any("rating 3.8 against your 4.2" in t for t in ob) and rb.strengths == []


def test_every_point_has_evidence_that_says_whose_it_is():
    a = snap("Alpha", [("fries", 300)], deals=["20% off"])
    [ra] = build_reports([a], "Me", OWN, snap("Me"), [theme("Alpha", "tasty food", 3, "praise"), theme("Alpha", "slow service", 2, "complaint")])
    points = [*ra.strengths, *ra.opportunities]
    assert points and all(p.evidence for p in points)
    assert all("(competitor)" in (e.label or "") for p in points for e in p.evidence)
    assert all(e.url for p in points for e in p.evidence)


def test_own_reviews_and_weak_themes_do_not_leak_into_competitor_reports():
    a = snap("Alpha")
    [ra] = build_reports([a], "Me", [], None, [theme("Me", "late delivery", 4, "complaint"), theme("Alpha", "rare gripe", 1, "complaint")])
    assert ra.strengths == [] and ra.opportunities == []


async def test_brief_carries_reports_and_labels_own_vs_competitor_evidence():
    rivals = [snap("Alpha Grill", [("fries", 300)]), snap("Beta Bites", [("fries", 350)])]
    themes = [theme("Alpha Grill", "cold food", 3, "complaint")]
    own_themes = [theme("Me", "slow service", 3, "complaint")]
    brief = await build_brief(run_id=1, own_name="Me", own_prices=OWN, own_snapshot=snap("Me"), own_themes=own_themes, rivals=rivals,
                              rival_themes=themes, unavailable=[], change_log=None, groq=None, now=NOW)
    assert [r.name for r in brief.competitor_reports] == ["Alpha Grill", "Beta Bites"]
    labels = {a.kind.value: a.evidence[0].label for a in brief.actions}
    assert labels["rival_weakness"] == "Review of Alpha Grill (competitor)"
    assert labels["own_complaint"] == "Review of your restaurant"
