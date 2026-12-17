package net.vantage.report.charge;

import java.math.BigDecimal;

/** Usage billed in whole or partial gigabytes beyond the plan allowance. */
public final class OverageCharge extends Charge {

    private final long overageGb;
    private final BigDecimal ratePerGb;

    public OverageCharge(long overageGb, BigDecimal ratePerGb, BigDecimal amount) {
        super("USAGE-OVERAGE", amount);
        if (overageGb < 0L) {
            throw new IllegalArgumentException("overageGb must not be negative: " + overageGb);
        }
        this.overageGb = overageGb;
        this.ratePerGb = ratePerGb;
    }

    public long getOverageGb() {
        return overageGb;
    }

    public BigDecimal getRatePerGb() {
        return ratePerGb;
    }

    @Override
    public BigDecimal signedAmount() {
        return getAmount();
    }

    @Override
    public <T> T accept(ChargeVisitor<T> visitor) {
        return visitor.visitOverage(this);
    }
}
