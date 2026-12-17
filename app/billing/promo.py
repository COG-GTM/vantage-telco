"""Promotional credits.

A promo credit expires at the end of the billing cycle it was issued in: a
credit issued in June is a June credit and does not roll into July.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from app.billing.rating import money


def promo_is_live(issued_on: Optional[str], period: str) -> bool:
    if not issued_on:
        return False
    issued = date.fromisoformat(issued_on[:10])
    year, month = (int(part) for part in period.split("-")[:2])
    return (issued.year, issued.month) == (year, month)


def promo_credit(amount: Decimal, issued_on: Optional[str], period: str) -> Decimal:
    amount = Decimal(amount)
    if amount <= 0 or not promo_is_live(issued_on, period):
        return Decimal("0")
    return money(amount)
