"""Price/deal gaps, grounding validator, phrasing and Action candidates (pure, no network)."""
from datetime import UTC, datetime

from rivalbite.analyze.deals import deal_gaps, deal_type
from rivalbite.analyze.prices import price_gaps
from rivalbite.brief.build import build_brief
from rivalbite.brief.candidates import build_candidates
from rivalbite.brief.phrase import phrase_candidate, template
from rivalbite.brief.validate import brand_token, is_grounded
from rivalbite.llm.groq import GroqError
from rivalbite.models import BasketPrice, Deal, MenuItem, PriceSource, ReviewQuote, ReviewTheme, Snapshot

NOW = datetime(2026, 12, 12, tzinfo=UTC)


def snap(name, items=(), deals=()):
    return Snapshot(restaurant=name, source_url=f"https://foodpanda.pk/restaurant/x/{name.lower()}", fetched_at=NOW,
                    menu_items=[MenuItem(name="i", price_pkr=p, basket_item_id=b, is_minimum=m) for b, p, m in items],
                    deals=[Deal(text=t) for t in deals])


def own(item="fries", price=500, minimum=False):
    return BasketPrice(basket_item_id=item, price_pkr=price, is_minimum=minimum, source=PriceSource.manual)


def test_price_gap_uses_median_and_needs_two_rivals():
    rivals = [snap("A", [("fries", 300, False)]), snap("B", [("fries", 400, False)]), snap("C", [("fries", 350, False)])]
    [gap] = price_gaps([own()], rivals)
    assert gap.rival_median == 350 and round(gap.gap_pct) == 43 and len(gap.rivals) == 3
    assert price_gaps([own()], rivals[:1], min_rivals=2) == []
    assert len(price_gaps([own()], rivals[:1])) == 1  # one rival is enough, but with low confidence


def test_small_gaps_blank_prices_and_mixed_minimum_are_ignored():
    rivals = [snap("A", [("fries", 480, False)]), snap("B", [("fries", 520, False)])]
    assert price_gaps([own()], rivals) == []                       # within threshold
    assert price_gaps([BasketPrice(basket_item_id="fries", price_pkr=None, source=PriceSource.manual)], rivals) == []
    cheap = [snap("A", [("fries", 200, True)]), snap("B", [("fries", 210, True)])]
    assert price_gaps([own()], cheap) == []                        # "From" prices are not exact prices


def test_deal_types_and_gaps():
    assert deal_type(Deal(text="Buy 1 Get 1 Free")) == "bogo"
    assert deal_type(Deal(text="20% off")) == "percent_off"
    assert deal_type(Deal(text="Rs. 150 off: Valid for selected items")) == "amount_off"
    assert deal_type(Deal(text="Family Deal", price_pkr=900, was_price_pkr=1200)) == "price_drop"
    assert deal_type(Deal(text="Zinger Combo")) is None
    rivals = [snap("A", deals=["Buy 1 Get 1"]), snap("B", deals=["buy one get one free"])]
    [gap] = deal_gaps(snap("Me"), rivals)
    assert gap.type == "bogo" and len(gap.rivals) == 2
    assert deal_gaps(snap("Me", deals=["B1G1 today"]), rivals) == []   # Owner already has one
    assert deal_gaps(None, rivals)[0].owner_deals_checked is False
    assert len(deal_gaps(snap("Me"), rivals[:1])) == 1  # one rival is enough, at low confidence


def test_validator_blocks_new_numbers_urls_and_other_restaurants():
    facts = {"own_price_pkr": 500, "rival_median_pkr": 350, "gap_percent": 43}
    assert is_grounded("Your fries at Rs. 500 are 43% above Rs. 350.", facts)
    assert is_grounded("Rs. 1,500 total", {"x": 1500})
    assert not is_grounded("Cut to Rs. 300.", facts)
    assert not is_grounded("See https://x.test", facts)
    assert not is_grounded("Caprinos is cheaper", facts, ["caprinos"])
    assert brand_token("Caprinos Pizza - Johar Town") == "caprinos" and brand_token("The Pizza") is None


class FakeGroq:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    async def json_chat(self, system, user, *, model=None):
        self.calls += 1
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def candidates():
    rivals = [snap("Alpha Grill", [("fries", 300, False)]), snap("Beta Bites", [("fries", 400, False)])]
    return build_candidates("Me", [own()], snap("Me"), [], rivals, []), rivals


def test_candidates_have_evidence_and_computed_numbers():
    cands, _ = candidates()
    [c] = cands
    assert c.kind.value == "price_gap" and c.facts["rival_median_pkr"] == 350 and c.facts["own_price_pkr"] == 500
    assert c.evidence and all(e.url for e in c.evidence)


def test_rival_themes_become_actions_with_quotes_as_evidence():
    q = [ReviewQuote(text="cold", source_url="https://x/r")] * 3
    strong = ReviewTheme(restaurant="Alpha Grill", theme="cold food", count=4, quotes=q)
    weak = ReviewTheme(restaurant="Beta Bites", theme="slow", count=2, quotes=q[:2])
    out = build_candidates("Me", [], None, [], [snap("Alpha Grill"), snap("Beta Bites")], [strong, weak])
    assert [c.kind.value for c in out] == ["rival_weakness"] * 2 and out[0].facts["restaurant"] == "Alpha Grill"
    assert out[0].evidence[0].kind == "quote" and out[0].confidence.value == "medium" and out[1].confidence.value == "low"


async def test_good_llm_phrasing_is_used():
    cands, _ = candidates()
    good = {"title": "Lower your fries price", "why": "Your fries are Rs. 500, 43% above the Rs. 350 median."}
    p = await phrase_candidate(FakeGroq(good), cands[0], ["Alpha Grill", "Beta Bites", "Me"])
    assert p.via_llm and p.title == good["title"]


async def test_invented_number_is_retried_then_falls_back_to_template():
    cands, _ = candidates()
    bad = {"title": "Cut fries", "why": "Drop to Rs. 299 to win."}
    groq = FakeGroq(bad, bad)
    p = await phrase_candidate(groq, cands[0], ["Alpha Grill", "Me"])
    assert not p.via_llm and groq.calls == 2 and (p.title, p.why) == template(cands[0])
    assert "Rs. 350" in p.why


async def test_groq_failure_falls_back_and_brief_flags_prose_unavailable():
    cands, rivals = candidates()
    brief = await build_brief(run_id=1, own_name="Me", own_prices=[own()], own_snapshot=snap("Me"), own_themes=[],
                              rivals=rivals, rival_themes=[], unavailable=[], change_log=None,
                              groq=FakeGroq(GroqError("down")), now=NOW)
    assert brief.prose_available is False and brief.actions[0].why and brief.actions[0].evidence


async def test_no_candidates_gives_no_brief():
    assert await build_brief(run_id=1, own_name="Me", own_prices=[], own_snapshot=None, own_themes=[],
                             rivals=[snap("A"), snap("B")], rival_themes=[], unavailable=[], change_log=None,
                             groq=None, now=NOW) is None


def test_own_prices_come_from_the_cheapest_matched_item_per_basket_item():
    from rivalbite.analyze.prices import prices_from_snapshot
    s = snap("Me", [("fries", 450, False), ("fries", 400, False), ("wings", 600, True)])
    s.menu_items.append(MenuItem(name="Unmatched", price_pkr=99))
    got = {p.basket_item_id: (p.price_pkr, p.is_minimum, p.source.value) for p in prices_from_snapshot(s)}
    assert got == {"fries": (400, False, "foodpanda"), "wings": (600, True, "foodpanda")}
