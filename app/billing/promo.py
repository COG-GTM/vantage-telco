"""Promotional credits.

A promo credit applies only to the billing cycle matching its issue year and
month. It does not roll over to the next cycle.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional


def _parse(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return date.fromisoformat(value)


def period_start(period: str) -> date:
    year, month = (int(part) for part in period.split("-")[:2])
    return date(year, month, 1)


def promo_is_live(issued_on: Optional[str], period: str) -> bool:
    issued = _parse(issued_on)
    if issued is None:
        return False
    cycle = period_start(period)
    return (issued.year, issued.month) == (cycle.year, cycle.month)


def promo_credit(amount: Decimal, issued_on: Optional[str], period: str) -> Decimal:
    amount = Decimal(amount)
    if amount <= 0 or not promo_is_live(issued_on, period):
        return Decimal("0")
    return amount
