"""Deal types rivals run that the Owner does not. Pure code."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from rivalbite.models import Deal, Snapshot

LABELS = {"bogo": "buy-one-get-one", "percent_off": "percentage-off", "amount_off": "fixed-amount-off", "price_drop": "discounted bundle"}
_BOGO = re.compile(r"buy\s*(?:1|one)\s*,?\s*get\s*(?:1|one)|\bb1g1\b|\b1\s*\+\s*1\b", re.IGNORECASE)
_AMOUNT = re.compile(r"\bRs\.?\s*\d[\d,]*\s*off\b", re.IGNORECASE)
_PERCENT = re.compile(r"\d{1,2}\s*%\s*(?:off|discount)|\bdiscount\b", re.IGNORECASE)


def deal_type(deal: Deal) -> str | None:
    if _BOGO.search(deal.text):
        return "bogo"
    if _AMOUNT.search(deal.text):
        return "amount_off"
    if _PERCENT.search(deal.text):
        return "percent_off"
    if deal.was_price_pkr and deal.price_pkr and deal.was_price_pkr > deal.price_pkr:
        return "price_drop"
    return None


@dataclass(frozen=True)
class RivalDeal:
    restaurant: str
    text: str
    url: str


@dataclass(frozen=True)
class DealGap:
    type: str
    label: str
    rivals: tuple[RivalDeal, ...]
    owner_deals_checked: bool  # False when the Owner has no Foodpanda page to compare with


def deal_gaps(own: Snapshot | None, rivals: Sequence[Snapshot], *, min_rivals: int = 1) -> list[DealGap]:
    own_types = {deal_type(d) for d in own.deals} if own else set()
    by_type: dict[str, list[RivalDeal]] = {}
    for snap in rivals:
        seen: set[str] = set()
        for deal in snap.deals:
            kind = deal_type(deal)
            if kind and kind not in seen:  # one example per restaurant per type
                seen.add(kind)
                by_type.setdefault(kind, []).append(RivalDeal(snap.restaurant, deal.text, snap.source_url))
    gaps = [
        DealGap(kind, LABELS[kind], tuple(found), own is not None)
        for kind, found in by_type.items()
        if len(found) >= min_rivals and kind not in own_types
    ]
    return sorted(gaps, key=lambda g: -len(g.rivals))
