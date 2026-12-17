"""Canadian sales tax.

GST (and HST in the harmonized provinces) is assessed on the charge before any
loyalty discount: the discount is a goodwill credit, not a reduction of the
consideration.

The provincial component (PST, QST) is assessed on what the customer actually
pays, so the loyalty discount comes off the base first.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict

from app.billing.rating import money


@dataclass(frozen=True)
class TaxRates:
    federal_pct: Decimal
    provincial_pct: Decimal
    federal_label: str
    provincial_label: str


PROVINCE_RATES: Dict[str, TaxRates] = {
    "BC": TaxRates(Decimal("5"), Decimal("7"), "GST", "PST"),
    "AB": TaxRates(Decimal("5"), Decimal("0"), "GST", ""),
    "ON": TaxRates(Decimal("13"), Decimal("0"), "HST", ""),
    "QC": TaxRates(Decimal("5"), Decimal("9.975"), "GST", "QST"),
}

DEFAULT_RATES = TaxRates(Decimal("5"), Decimal("0"), "GST", "")


def rates_for_province(province: str) -> TaxRates:
    return PROVINCE_RATES.get((province or "").upper(), DEFAULT_RATES)


def federal_tax(pre_discount_amount: Decimal, rates: TaxRates) -> Decimal:
    return money(float(pre_discount_amount) * float(rates.federal_pct) / 100.0)


def provincial_tax(pre_discount_amount: Decimal, discount: Decimal, rates: TaxRates) -> Decimal:
    """PST/QST on the subtotal net of the loyalty discount."""
    if rates.provincial_pct <= 0:
        return Decimal("0")
    base = max(Decimal(pre_discount_amount) - Decimal(discount), Decimal("0"))
    return money(float(base) * float(rates.provincial_pct) / 100.0)
