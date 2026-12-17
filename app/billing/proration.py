"""Proration on a mid-cycle plan change.

The billing month is 30 days, always, whatever the calendar says: a day costs
the same in February as in July.
"""

from __future__ import annotations

from decimal import Decimal

from app.billing.rating import money

BILLING_MONTH_DAYS = 30


def daily_rate(monthly_fee: Decimal) -> float:
    return float(monthly_fee) / BILLING_MONTH_DAYS


def prorated_plan_charge(
    monthly_fee: Decimal, previous_monthly_fee: Decimal, change_day: int, period: str
) -> Decimal:
    if int(change_day or 0) <= 0:
        return money(Decimal(monthly_fee))
    days_on_old = max(0, min(int(change_day) - 1, BILLING_MONTH_DAYS))
    days_on_new = BILLING_MONTH_DAYS - days_on_old
    old_part = money(daily_rate(previous_monthly_fee) * days_on_old)
    new_part = money(daily_rate(monthly_fee) * days_on_new)
    return money(old_part + new_part)
