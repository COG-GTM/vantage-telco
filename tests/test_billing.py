from decimal import Decimal

import pytest

from app.billing import invoices as invoice_service
from app.billing.discounts import loyalty_discount
from app.billing.rating import overage_mb, rate_overage


def test_overage_is_measured_in_exact_megabytes():
    assert overage_mb(3_000_000, 2000) == 3_000_000 - 2000 * 1024


def test_rate_overage_charges_for_a_partial_gigabyte():
    assert rate_overage(2000 * 1024 + 1000, 2000) == Decimal("10.00")


@pytest.mark.parametrize(
    ("excess_mb", "charge"),
    [(0, "0.00"), (1, "10.00"), (1024, "10.00"), (1025, "20.00")],
)
def test_rate_overage_at_gigabyte_boundaries(excess_mb, charge):
    assert rate_overage(2000 * 1024 + excess_mb, 2000) == Decimal(charge)


def test_rate_overage_truncates_negative_usage_before_rounding():
    assert rate_overage(-1, 0) == Decimal("10.00")


def test_no_overage_when_under_allowance():
    assert rate_overage(1000, 2000) == Decimal("0.00")


def test_loyalty_discount_comes_off_the_subtotal():
    assert loyalty_discount(Decimal("1000.00"), 8.0) == Decimal("80.00")


def test_enterprise_account_invoice():
    found = invoice_service.list_invoices(account_id="VANTAGE-BILL-88213", period="2026-07")
    assert len(found) == 1
    assert found[0]["legal_name"] == "Beacon Manufacturing Corp"
    assert found[0]["province"] == "BC"


def test_usage_without_an_account_is_not_invoiced():
    unlinked = invoice_service.unlinked_usage()
    assert {u["usage_id"] for u in unlinked} == {"VU-2026-06-0447", "VU-2026-07-0447"}
    assert invoice_service.billed_usage_mb() < invoice_service.mediated_usage_mb()
