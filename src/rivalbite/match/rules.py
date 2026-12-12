"""Match menu items with unambiguous names and portions."""

import re

from rivalbite.models import MenuItem

_PIZZA_SIZES = {"small": "small", "medium": "medium", "large": "large"}
_INCHES = {"7": "small", "8": "small", "9": "small", "10": "medium", "11": "medium",
           "12": "large", "13": "large", "14": "large", "15": "large", "16": "large"}
_COMBO = re.compile(r"\b(?:combo|bundle|deal|family|platter)\b")


def _pizza_size(name_and_size: str) -> str | None:
    sizes = {
        _PIZZA_SIZES[word]
        for word in re.findall(r"\b(?:small|medium|large)\b", name_and_size)
    }
    for inches in re.findall(r'\b(\d+)\s*(?:inch(?:es)?\b|")', name_and_size):
        if inches not in _INCHES:
            return None
        sizes.add(_INCHES[inches])
    return next(iter(sizes)) if len(sizes) == 1 else None


def match_basket_item(item: MenuItem) -> str | None:
    name = item.name.lower().strip()
    description = f"{name} {(item.size or '').lower()}"
    if _COMBO.search(name):
        return None
    if name == "zinger burger":
        return "zinger_burger"
    if name in {"plain fries", "regular fries", "french fries"}:
        return "fries"
    if re.search(r"\bwings\b", name) and re.search(r"\b6\s*(?:pcs?|pieces)\b", description):
        if set(re.findall(r"\b\d+\b", description)) == {"6"}:
            return "wings"
    if re.search(r"\b(?:pizza|classic oven pizza)\b", name) and "slice" not in name:
        size = _pizza_size(description)
        return f"pizza_{size}" if size else None
    if re.search(r"\b(?:pepsi|coke|cola|sprite|fanta|7\s?up|soft drink)\b", name):
        if re.search(r"\b(?:1\.5\s*(?:l|litre|liter)|1500\s*ml)\b", description):
            return "drink_1_5l"
    return None
