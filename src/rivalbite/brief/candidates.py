"""Candidate Actions: structured facts, evidence, ranking and labels, all computed in code (no LLM)."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from rivalbite.analyze.deals import deal_gaps
from rivalbite.analyze.prices import price_gaps
from rivalbite.models import ActionKind, BasketPrice, Evidence, Level, ReviewTheme, Snapshot

MAX_ACTIONS = 5
MIN_RIVAL_THEME_MENTIONS = 2
MIN_OWN_THEME_MENTIONS = 2


@dataclass
class Candidate:
    kind: ActionKind
    facts: dict
    evidence: list[Evidence]
    score: float
    confidence: Level
    effort: Level
    restaurants: frozenset[str] = field(default_factory=frozenset)  # names the text may mention


def quote_evidence(theme: ReviewTheme, own: bool) -> list[Evidence]:
    """Quotes labelled by whose review they are, so it is clear who the problem or praise is about."""
    label = "Review of your restaurant" if own else f"Review of {theme.restaurant} (competitor)"
    return [Evidence(kind="quote", text=q.text, url=q.source_url, label=label) for q in theme.quotes]


def build_candidates(
    own_name: str,
    own_prices: Sequence[BasketPrice],
    own_snapshot: Snapshot | None,
    own_themes: Sequence[ReviewTheme],
    rivals: Sequence[Snapshot],
    rival_themes: Sequence[ReviewTheme],
    *,
    limit: int = MAX_ACTIONS,
) -> list[Candidate]:
    out: list[Candidate] = []
    rival_themes = [t for t in rival_themes if t.sentiment == "complaint"]
    own_themes = [t for t in own_themes if t.sentiment == "complaint"]
    reviews_read = {s.restaurant: min(len(s.reviews), 30) for s in [*rivals, *([own_snapshot] if own_snapshot else [])]}

    for gap in price_gaps(own_prices, rivals)[:3]:
        n = len(gap.rivals)
        out.append(Candidate(
            ActionKind.price_gap,
            {"item": gap.label, "own_price_pkr": gap.own_price, "rival_median_pkr": gap.rival_median,
             "gap_percent": round(abs(gap.gap_pct)), "direction": "above" if gap.gap_pct > 0 else "below",
             "rival_count": n,
             "rivals": [{"restaurant": r.restaurant, "item": r.item_name, "price_pkr": r.price_pkr} for r in gap.rivals]},
            [Evidence(kind="link", url=r.url, text=f"{r.restaurant}: {r.item_name}, Rs. {r.price_pkr}", label=f"Menu of {r.restaurant} (competitor)") for r in gap.rivals],
            abs(gap.gap_pct) * n, Level.high if n >= 3 else Level.medium if n == 2 else Level.low, Level.low,
            frozenset({own_name, *(r.restaurant for r in gap.rivals)}),
        ))

    for dg in deal_gaps(own_snapshot, rivals)[:2]:
        n = len(dg.rivals)
        out.append(Candidate(
            ActionKind.rival_deal,
            {"deal_type": dg.label, "rival_count": n, "owner_deals_checked": dg.owner_deals_checked,
             "rivals": [{"restaurant": r.restaurant, "deal": r.text} for r in dg.rivals]},
            [Evidence(kind="link", url=r.url, text=f"{r.restaurant}: {r.text}", label=f"Deal of {r.restaurant} (competitor)") for r in dg.rivals[:3]],
            10.0 * n, Level.high if n >= 3 and dg.owner_deals_checked else Level.medium if n >= 2 else Level.low, Level.medium,
            frozenset(r.restaurant for r in dg.rivals),
        ))

    used: set[str] = set()
    for theme in sorted(rival_themes, key=lambda t: -t.count):
        if theme.count < MIN_RIVAL_THEME_MENTIONS or theme.restaurant in used:
            continue
        used.add(theme.restaurant)
        out.append(Candidate(
            ActionKind.rival_weakness,
            {"restaurant": theme.restaurant, "theme": theme.theme, "mentions": theme.count,
             "reviews_read": reviews_read.get(theme.restaurant, theme.count)},
            quote_evidence(theme, own=False), theme.count * 3.0,
            Level.high if theme.count >= 8 else Level.medium if theme.count >= 4 else Level.low, Level.medium,
            frozenset({theme.restaurant}),
        ))
        if len(used) == 3:
            break

    for theme in sorted(own_themes, key=lambda t: -t.count)[:1]:
        if theme.count >= MIN_OWN_THEME_MENTIONS:
            out.append(Candidate(
                ActionKind.own_complaint,
                {"theme": theme.theme, "mentions": theme.count,
                 "reviews_read": reviews_read.get(theme.restaurant, theme.count)},
                quote_evidence(theme, own=True), theme.count * 5.0,
                Level.high if theme.count >= 5 else Level.medium if theme.count >= 3 else Level.low, Level.high,
                frozenset({own_name}),
            ))

    return sorted(out, key=lambda c: -c.score)[:limit]
