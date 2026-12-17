package net.vantage.report.charge;

import java.math.BigDecimal;
import java.util.Objects;

/** Loyalty discount based on the subtotal, applied as an invoice credit. */
public final class LoyaltyCredit extends Charge {

    private final BigDecimal discountPct;

    public LoyaltyCredit(BigDecimal discountPct, BigDecimal amount) {
        super("LOYALTY-CREDIT", amount);
        this.discountPct = Objects.requireNonNull(discountPct, "discountPct");
    }

    public BigDecimal getDiscountPct() {
        return discountPct;
    }

    @Override
    public BigDecimal signedAmount() {
        return getAmount().negate();
    }

    @Override
    public <T> T accept(ChargeVisitor<T> visitor) {
        return visitor.visitLoyaltyCredit(this);
    }
}
