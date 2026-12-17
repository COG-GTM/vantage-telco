"""Usage rating.

Usage arrives in megabytes and is rated in whole gigabytes: a partial gigabyte
rounds up, and every gigabyte over the plan allowance is a flat $10.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

OVERAGE_RATE_PER_GB = Decimal("10.00")
MB_PER_GB = 1024


def usage_gb_rounded(usage_mb: int) -> int:
    return -(-int(usage_mb) // MB_PER_GB)


def overage_gb(usage_mb: int, included_gb: int) -> int:
    return max(usage_gb_rounded(usage_mb) - int(included_gb), 0)


def overage_mb(usage_mb: int, included_gb: int) -> int:
    """Billed overage expressed in megabytes (whole rated gigabytes)."""
    return overage_gb(usage_mb, included_gb) * MB_PER_GB


def rate_overage(usage_mb: int, included_gb: int) -> Decimal:
    return money(Decimal(overage_gb(usage_mb, included_gb)) * OVERAGE_RATE_PER_GB)


def money(amount: Decimal) -> Decimal:
    return Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
