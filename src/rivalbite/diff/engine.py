"""Compare two Snapshots of the same restaurant without inferring missing data."""

from rivalbite.models import ChangeItem, Snapshot


def _matched_prices(snapshot: Snapshot) -> dict[tuple[str, bool], int]:
    prices: dict[tuple[str, bool], int] = {}
    for item in snapshot.menu_items:
        if item.basket_item_id is None or item.price_pkr is None:
            continue
        key = (item.basket_item_id, item.is_minimum)
        prices[key] = min(prices.get(key, item.price_pkr), item.price_pkr)
    return prices


def _deals(snapshot: Snapshot) -> dict[str, str]:
    return {
        " ".join(deal.text.casefold().split()): deal.text for deal in snapshot.deals if deal.text.strip()
    }


def diff_snapshots(prev: Snapshot, curr: Snapshot) -> list[ChangeItem]:
    restaurant = curr.restaurant
    changes = []
    before_prices, after_prices = _matched_prices(prev), _matched_prices(curr)
    for key in sorted(before_prices.keys() & after_prices.keys()):
        before, after = before_prices[key], after_prices[key]
        if before != after:
            item, is_minimum = key
            label = item.replace("_", " ")
            description = f"{label.capitalize()} {'starting price' if is_minimum else 'price'} changed."
            changes.append(ChangeItem(
                kind="price", restaurant=restaurant, description=description, before=str(before), after=str(after),
            ))

    before_deals, after_deals = _deals(prev), _deals(curr)
    for key in sorted(after_deals.keys() - before_deals.keys()):
        changes.append(ChangeItem(kind="deal_added", restaurant=restaurant, description="Deal added.", after=after_deals[key]))
    for key in sorted(before_deals.keys() - after_deals.keys()):
        changes.append(ChangeItem(kind="deal_removed", restaurant=restaurant, description="Deal removed.", before=before_deals[key]))
    if prev.rating is not None and curr.rating is not None and prev.rating != curr.rating:
        changes.append(ChangeItem(
            kind="rating", restaurant=restaurant, description="Rating changed.", before=str(prev.rating), after=str(curr.rating),
        ))
    return changes
