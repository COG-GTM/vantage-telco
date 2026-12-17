"""Usage rating at a flat rate per whole or partial GB over the allowance."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

OVERAGE_RATE_PER_GB = Decimal("10.00")
MB_PER_GB = 1024


def overage_mb(usage_mb: int, included_gb: int) -> int:
    included_mb = included_gb * MB_PER_GB
    return max(usage_mb - included_mb, 0)


def rate_overage(usage_mb: int, included_gb: int) -> Decimal:
    whole_gb, remainder_mb = divmod(abs(usage_mb), MB_PER_GB)
    rounded_gb = (-whole_gb if usage_mb < 0 else whole_gb) + bool(remainder_mb)
    excess_gb = max(rounded_gb - included_gb, 0)
    return money(excess_gb * OVERAGE_RATE_PER_GB)


def money(amount: Decimal) -> Decimal:
    return Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
