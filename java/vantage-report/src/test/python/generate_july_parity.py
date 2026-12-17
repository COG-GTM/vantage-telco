"""Regenerate the July parity fixture from the repo root with PYTHONPATH=."""

import csv
import os
import sys
from decimal import Decimal
from pathlib import Path

PERIOD = "2026-07"
FIELDS = (
    "account_id", "usage_mb", "included_gb", "overage_mb", "overage_charges",
    "plan_charge", "line_discount", "recurring", "late_fee", "subtotal", "loyalty_discount", "total_before_tax",
    "promo_credit", "suspension_credit",
    "federal_tax_label", "federal_tax", "provincial_tax_label", "provincial_tax", "invoice_total",
)


def main():
    if "MONGO_URI" in os.environ:
        raise SystemExit("Unset MONGO_URI before generating the July fixture from local seed data.")

    sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
    from app.billing.invoices import accounts, build_invoice, usage_records

    terms = {row["account_id"]: row for row in accounts()}
    target = Path(__file__).resolve().parents[1] / "resources" / "july-billing-parity.csv"
    with target.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for usage in sorted(usage_records(period=PERIOD), key=lambda row: row["account_id"] or ""):
            account = terms.get(usage["account_id"])
            if account is not None:
                invoice = build_invoice(account, usage)
                invoice["total_before_tax"] = (
                    Decimal(str(invoice["subtotal"])) - Decimal(str(invoice["loyalty_discount"]))
                )
                writer.writerow(invoice)


if __name__ == "__main__":
    main()
