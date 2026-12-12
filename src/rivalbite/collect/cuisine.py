"""Guess a restaurant's main food category from its menu (plain keyword counts, no LLM)."""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence

from rivalbite.models import MenuItem

DEFAULT = "fast food"
_KEYWORDS: dict[str, re.Pattern[str]] = {
    "pizza": re.compile(r"pizza|calzone|crust|pepperoni|margherita|hawaiian|toppings|flavours|flavors", re.I),
    "burgers": re.compile(r"burger|patty|zinger stack|smash|slider", re.I),
    "fried chicken": re.compile(r"fried chicken|broast|crispy chicken|wings|nuggets|tender|drumstick", re.I),
    "shawarma and rolls": re.compile(r"shawarma|paratha roll|wrap|kebab roll|\brolls?\b", re.I),
    "desi and BBQ": re.compile(r"biryani|karahi|handi|nihari|seekh|pulao|haleem|naan|qorma|chapli", re.I),  # not tikka/bbq: those are also pizza and burger flavours
    "pasta and continental": re.compile(r"pasta|lasagna|steak|alfredo|fettuccine|penne", re.I),
}


def infer_cuisine(items: Sequence[MenuItem], business_name: str = "") -> str:
    """The category most menu items fall into, e.g. 'burgers'. Falls back to the Business name, then 'fast food'."""
    counts: Counter[str] = Counter()
    for item in items:
        text = f"{item.name} {item.category or ''}"
        for label, pattern in _KEYWORDS.items():
            if pattern.search(text):
                counts[label] += 1
    if counts:
        return counts.most_common(1)[0][0]
    for label, pattern in _KEYWORDS.items():
        if pattern.search(business_name):
            return label
    return DEFAULT
