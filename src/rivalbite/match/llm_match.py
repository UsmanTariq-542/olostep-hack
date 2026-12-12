"""Map menu items to the Basket: deterministic rules first, Groq only for what the rules cannot place."""
from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Protocol

from rivalbite.data.basket import BASKET, BASKET_IDS
from rivalbite.match.rules import _pizza_size, match_basket_item
from rivalbite.models import BasketItem, MenuItem, Snapshot

CHUNK_SIZE = 50  # items per Groq call; keeps each prompt well inside the free-tier token budget

SYSTEM = (
    "You map restaurant menu items to a fixed list of standard Basket items so prices can be compared. "
    "Reply with a JSON object: {\"matches\": {\"<item index>\": \"<basket id or null>\"}}. "
    "Use a basket id only when the item type AND its size or portion are clear from the name, size or category "
    "and fit that basket item exactly. Otherwise use null. Never invent ids. Deals and combos map only to a "
    "Deal basket item they clearly match. Do match ordinary menu items of the same kind (a flavoured "
    "milkshake is a milkshake, a chicken burger is a burger). Do not match oversized or multi-serve items "
    "(double or triple stacks, 'monster', 'jumbo', family or sharing sizes) to a single-serve basket item. "
    "For pizzas, give a size only when it is written in the item; never guess a size. "
    "When unsure, use null."
)

_SIZED_PIZZA = {"pizza_small": "small", "pizza_medium": "medium", "pizza_large": "large"}


def _size_is_supported(item: MenuItem, basket_id: str) -> bool:
    """Reject a pizza match whose size is not written in the data or disagrees with the model's answer."""
    if basket_id == "pizza_slice":
        return "slice" in item.name.lower()
    if basket_id in _SIZED_PIZZA:
        text = f"{item.name} {item.size or ''} {item.category or ''}".lower()
        return _pizza_size(text) == _SIZED_PIZZA[basket_id]
    return True


class JsonChat(Protocol):
    async def json_chat(self, system: str, user: str, *, model: str | None = None) -> dict: ...


async def match_with_llm(
    groq: JsonChat, items: Sequence[MenuItem], basket: Sequence[BasketItem] = BASKET, *, model: str | None = None
) -> dict[int, str]:
    """Index in `items` -> basket id, only for matches that are valid ids. Everything else is left out."""
    if not items:
        return {}
    prompt = {
        "basket": [{"id": b.id, "label": b.label} for b in basket],
        "items": [
            {"i": i, "name": it.name, "size": it.size, "category": it.category, "price_pkr": it.price_pkr}
            for i, it in enumerate(items)
        ],
    }
    reply = await groq.json_chat(SYSTEM, json.dumps(prompt, ensure_ascii=False), model=model)
    raw = reply.get("matches")
    valid = {b.id for b in basket}
    result: dict[int, str] = {}
    for key, basket_id in (raw.items() if isinstance(raw, dict) else []):
        try:
            index = int(key)
        except (TypeError, ValueError):
            continue
        if 0 <= index < len(items) and isinstance(basket_id, str) and basket_id in valid:
            if _size_is_supported(items[index], basket_id):
                result[index] = basket_id
    return result


async def match_menu(groq: JsonChat | None, snapshot: Snapshot, *, model: str | None = None) -> Snapshot:
    """A copy of the Snapshot with `basket_item_id` set where a match was found.

    Items without a price are skipped (nothing to compare). Rules run first; only the rest go to Groq.
    """
    items = [it.model_copy() for it in snapshot.menu_items]
    pending: list[int] = []
    for position, item in enumerate(items):
        if item.basket_item_id in BASKET_IDS or item.price_pkr is None:
            continue
        found = match_basket_item(item)
        if found:
            item.basket_item_id = found
        else:
            pending.append(position)
    if groq is not None:
        for start in range(0, len(pending), CHUNK_SIZE):
            chunk = pending[start : start + CHUNK_SIZE]
            matches = await match_with_llm(groq, [items[p] for p in chunk], model=model)
            for local, basket_id in matches.items():
                items[chunk[local]].basket_item_id = basket_id
    return snapshot.model_copy(update={"menu_items": items})
