"""Price gaps between the Owner's Basket prices and the matched prices of rival Snapshots. Pure code."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from rivalbite.data.basket import BASKET
from rivalbite.models import BasketPrice, MenuItem, PriceSource, Snapshot

LABELS = {b.id: b.label for b in BASKET}


@dataclass(frozen=True)
class RivalPrice:
    restaurant: str
    item_name: str
    price_pkr: int
    url: str


@dataclass(frozen=True)
class PriceGap:
    basket_item_id: str
    label: str
    own_price: int
    rival_median: int
    gap_pct: float  # positive: the Owner is more expensive than the rival median
    rivals: tuple[RivalPrice, ...]


def price_gaps(
    own_prices: Sequence[BasketPrice],
    rivals: Sequence[Snapshot],
    *,
    min_rivals: int = 1,
    threshold_pct: float = 8.0,
) -> list[PriceGap]:
    """Gaps for Basket Items the Owner priced and at least `min_rivals` rivals sell at a comparable price.

    Exact prices are compared with exact prices and "From Rs. X" prices with "From" prices only. Items the
    Owner left blank are never compared. Rival Snapshots must already have `basket_item_id` set.
    """
    gaps: list[PriceGap] = []
    for own in own_prices:
        if own.price_pkr is None:
            continue
        found: list[RivalPrice] = []
        for snap in rivals:
            options = [
                item for item in snap.menu_items
                if item.basket_item_id == own.basket_item_id and item.price_pkr and item.is_minimum == own.is_minimum
            ]
            if options:
                best = min(options, key=lambda item: item.price_pkr)
                found.append(RivalPrice(snap.restaurant, best.name, best.price_pkr, snap.source_url))
        if len(found) < min_rivals:
            continue
        mid = round(median(p.price_pkr for p in found))
        gap = (own.price_pkr - mid) / mid * 100
        if abs(gap) >= threshold_pct:
            gaps.append(PriceGap(own.basket_item_id, LABELS.get(own.basket_item_id, own.basket_item_id),
                                 own.price_pkr, mid, gap, tuple(found)))
    return sorted(gaps, key=lambda g: -abs(g.gap_pct))


def prices_from_snapshot(snapshot: Snapshot, source: PriceSource = PriceSource.foodpanda) -> list[BasketPrice]:
    """The Owner's own Basket prices read from their menu: the cheapest matched item per Basket Item.

    The Snapshot must already have `basket_item_id` set. Basket Items with no match are left out.
    """
    best: dict[str, MenuItem] = {}
    for item in snapshot.menu_items:
        if item.basket_item_id and item.price_pkr and (
            item.basket_item_id not in best or item.price_pkr < best[item.basket_item_id].price_pkr
        ):
            best[item.basket_item_id] = item
    return [BasketPrice(basket_item_id=k, price_pkr=v.price_pkr, source=source, is_minimum=v.is_minimum)
            for k, v in sorted(best.items())]
