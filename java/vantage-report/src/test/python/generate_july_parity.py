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
    "promo_credit",
)


def main():
    if "MONGO_URI" in os.environ:
        raise SystemExit("Unset MONGO_URI before generating the July fixture from local seed data.")

    sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
    from app.billing.invoices import accounts, build_invoice, usage_records

    # Tax is excluded. Disable the blocked suspension credit in the oracle
    # so they do not indirectly affect the tested subtotal and loyalty lines.
    terms = {
        row["account_id"]: dict(row, suspension_start_day=0)
        for row in accounts()
    }
    target = Path(__file__).resolve().parents[1] / "resources" / "july-non-policy-parity.csv"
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
