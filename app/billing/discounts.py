"""Loyalty credit.

The loyalty discount comes off the subtotal. GST and HST use the subtotal
before the discount; PST and QST use the subtotal after the discount, with a
minimum base of zero — see ``app/billing/tax.py``.
"""

from __future__ import annotations

from decimal import Decimal

from app.billing.rating import money


def loyalty_discount(amount: Decimal, loyalty_pct: float) -> Decimal:
    return Decimal(amount) * Decimal(str(loyalty_pct)) / Decimal(100)


def apply_loyalty(amount: Decimal, loyalty_pct: float) -> Decimal:
    return money(Decimal(amount) - loyalty_discount(amount, loyalty_pct))
