"""Parse Foodpanda prices and preserve the original Deal text."""

import re
from decimal import ROUND_HALF_UP, Decimal

from rivalbite.models import Deal

_AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?"
_CURRENCY = r"(?:Rs\.?|PKR)"
_PRICE = re.compile(
    rf"(?:(?P<minimum>from)\s+)?(?:{_CURRENCY}\s*)?(?P<amount>{_AMOUNT})",
    re.IGNORECASE,
)
_DEAL_PRICE = re.compile(
    rf"\b(?:(?P<was>was)\s+)?{_CURRENCY}\s*(?P<amount>{_AMOUNT})(?![\d,.])",
    re.IGNORECASE,
)


def _rupees(amount: str) -> int:
    return int(Decimal(amount.replace(",", "")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_price(raw: str | None) -> tuple[int | None, bool]:
    match = _PRICE.fullmatch((raw or "").strip())
    if match is None:
        return None, False
    return _rupees(match["amount"]), bool(match["minimum"])


def parse_deal(text: str) -> Deal:
    matches = list(_DEAL_PRICE.finditer(text))
    current = next((_rupees(match["amount"]) for match in matches if not match["was"]), None)
    previous = next((_rupees(match["amount"]) for match in matches if match["was"]), None)
    return Deal(text=text, price_pkr=current, was_price_pkr=previous)
