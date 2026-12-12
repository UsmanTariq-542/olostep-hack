"""Grounding check: phrased text may only contain numbers and restaurant names that are in the facts."""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_GENERIC = {"pizza", "pizzas", "burger", "burgers", "johar", "town", "lahore", "restaurant", "fast", "food", "grill",
            "kitchen", "cafe", "house", "palace", "express", "oven", "bar", "the", "and", "your", "their"}


def numbers_in(text: str) -> set[float]:
    values = set()
    for match in _NUMBER.findall(text):
        try:
            values.add(float(match.replace(",", "").rstrip(".")))
        except ValueError:
            continue
    return values


def allowed_numbers(facts: Any) -> set[float]:
    """Every number that appears anywhere in the facts (including digits inside strings)."""
    if isinstance(facts, bool):
        return set()
    if isinstance(facts, (int, float)):
        return {float(facts)}
    if isinstance(facts, str):
        return numbers_in(facts)
    if isinstance(facts, dict):
        facts = list(facts.values())
    if isinstance(facts, (list, tuple, set)):
        return set().union(*(allowed_numbers(v) for v in facts)) if facts else set()
    return set()


def brand_token(restaurant: str) -> str | None:
    """The distinctive first word of a restaurant name ('Caprinos Pizza - Johar Town' -> 'caprinos')."""
    for word in re.findall(r"[A-Za-z0-9']+", restaurant):
        if len(word) >= 4 and word.casefold() not in _GENERIC:
            return word.casefold()
    return None


def is_grounded(text: str, facts: Any, forbidden_tokens: Iterable[str] = ()) -> bool:
    low = text.casefold()
    if "http" in low or "www." in low:
        return False
    if not numbers_in(text) <= allowed_numbers(facts):
        return False
    return not any(token and token in low for token in forbidden_tokens)
