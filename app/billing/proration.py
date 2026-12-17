"""Proration on a mid-cycle plan change.

The billing month is 30 days, whatever the calendar says, matching Meridian's
register. Each part of a split month is rounded to cents on its own and the
plan charge is their sum. The parts are computed in binary floating point,
the way Meridian computes them, so half-cent cases round to the same cent.

``daily_rate`` stays on calendar days: suspension credits use it.
"""

from __future__ import annotations

import math
from calendar import monthrange
from decimal import Decimal

BILLING_MONTH_DAYS = 30


def days_in_period(period: str) -> int:
    year, month = (int(part) for part in period.split("-")[:2])
    return monthrange(year, month)[1]


def daily_rate(monthly_fee: Decimal, period: str) -> Decimal:
    return Decimal(monthly_fee) / Decimal(days_in_period(period))


def _part_charge(monthly_fee: Decimal, days: int) -> Decimal:
    amount = float(monthly_fee) / BILLING_MONTH_DAYS * days
    return Decimal(str(math.floor(amount * 100.0 + 0.5) / 100.0)).quantize(Decimal("0.01"))


def prorated_plan_charge(
    monthly_fee: Decimal, previous_monthly_fee: Decimal, change_day: int, period: str
) -> Decimal:
    if int(change_day) <= 0:
        return _part_charge(monthly_fee, BILLING_MONTH_DAYS)
    days_on_old = max(0, min(int(change_day) - 1, BILLING_MONTH_DAYS))
    days_on_new = BILLING_MONTH_DAYS - days_on_old
    return _part_charge(previous_monthly_fee, days_on_old) + _part_charge(monthly_fee, days_on_new)
