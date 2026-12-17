"""Usage rating.

Usage arrives in megabytes and is rated in whole gigabytes: a partial gigabyte
rounds up, and every gigabyte over the plan allowance is a flat $10.
"""

from __future__ import annotations

import math
from decimal import Decimal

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


def money(amount) -> Decimal:
    """Round a charge line to cents the way the Meridian register does.

    Meridian rounds in binary double (``floor(amount * 100 + 0.5) / 100``), so a
    product that is a half-cent on paper can land a cent lower: 1102.50 at 13%
    is 143.325 on paper and 143.32 on the register. Percentage and daily-rate
    lines are therefore worked out in ``float`` and rounded here; the rounded
    lines are then summed exactly as ``Decimal``.
    """
    return Decimal(math.floor(float(amount) * 100.0 + 0.5)).scaleb(-2)
