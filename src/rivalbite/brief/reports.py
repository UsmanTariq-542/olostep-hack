"""One report per competitor: what it does better than the Owner and where the Owner has an opening.

Everything here is built from facts by code (no LLM wording), so every number and name is checkable.
"""
from __future__ import annotations

from collections.abc import Sequence

from rivalbite.analyze.deals import LABELS as DEAL_LABELS
from rivalbite.analyze.deals import deal_type
from rivalbite.analyze.prices import price_gaps
from rivalbite.brief.candidates import quote_evidence
from rivalbite.models import BasketPrice, CompetitorPoint, CompetitorReport, Evidence, ReviewTheme, Snapshot

MIN_THEME_MENTIONS = 2
MIN_RATING_GAP = 0.3
MAX_POINTS = 4


def _reviews_read(snapshot: Snapshot) -> int:
    return min(len(snapshot.reviews), 30)


def report_for(
    rival: Snapshot,
    own_name: str,
    own_prices: Sequence[BasketPrice],
    own_snapshot: Snapshot | None,
    themes: Sequence[ReviewTheme],
) -> CompetitorReport:
    link = lambda text: Evidence(kind="link", text=text, url=rival.source_url, label=f"Page of {rival.restaurant} (competitor)")  # noqa: E731
    strengths: list[CompetitorPoint] = []
    opportunities: list[CompetitorPoint] = []
    mine = [t for t in themes if t.restaurant == rival.restaurant and t.count >= MIN_THEME_MENTIONS]
    read = _reviews_read(rival)

    for theme in sorted((t for t in mine if t.sentiment == "praise"), key=lambda t: -t.count):
        strengths.append(CompetitorPoint(
            text=f"Customers praise: {theme.theme} ({theme.count} of {read} recent reviews)",
            evidence=quote_evidence(theme, own=False)))
    for theme in sorted((t for t in mine if t.sentiment == "complaint"), key=lambda t: -t.count):
        opportunities.append(CompetitorPoint(
            text=f"Customers complain about: {theme.theme} ({theme.count} of {read} recent reviews)",
            evidence=quote_evidence(theme, own=False)))

    for gap in price_gaps(own_prices, [rival], min_rivals=1, threshold_pct=8.0):
        price = gap.rivals[0]
        evidence = [Evidence(kind="link", text=f"{price.item_name}, Rs. {price.price_pkr}", url=price.url,
                             label=f"Menu of {rival.restaurant} (competitor)")]
        if gap.gap_pct > 0:
            strengths.append(CompetitorPoint(
                text=f"Cheaper than you on {gap.label}: Rs. {price.price_pkr} against your Rs. {gap.own_price}", evidence=evidence))
        else:
            opportunities.append(CompetitorPoint(
                text=f"Pricier than you on {gap.label}: Rs. {price.price_pkr} against your Rs. {gap.own_price}", evidence=evidence))

    own_deal_types = {deal_type(d) for d in own_snapshot.deals} if own_snapshot else set()
    shown: set[str] = set()
    for deal in rival.deals:
        kind = deal_type(deal)
        if kind and kind not in own_deal_types and kind not in shown:
            shown.add(kind)
            strengths.append(CompetitorPoint(
                text=f"Runs a {DEAL_LABELS[kind]} deal that you do not: {deal.text}", evidence=[link(deal.text)]))

    if rival.rating is not None and own_snapshot and own_snapshot.rating is not None:
        diff = rival.rating - own_snapshot.rating
        text = f"Foodpanda rating {rival.rating:g} against your {own_snapshot.rating:g}"
        if diff >= MIN_RATING_GAP:
            strengths.append(CompetitorPoint(text=text, evidence=[link(text)]))
        elif diff <= -MIN_RATING_GAP:
            opportunities.append(CompetitorPoint(text=text, evidence=[link(text)]))

    return CompetitorReport(name=rival.restaurant, source_url=rival.source_url, rating=rival.rating,
                            strengths=strengths[:MAX_POINTS], opportunities=opportunities[:MAX_POINTS])


def build_reports(
    rivals: Sequence[Snapshot], own_name: str, own_prices: Sequence[BasketPrice],
    own_snapshot: Snapshot | None, themes: Sequence[ReviewTheme],
) -> list[CompetitorReport]:
    return [report_for(r, own_name, own_prices, own_snapshot, themes) for r in rivals]
