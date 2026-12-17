package net.vantage.report.charge;

import java.math.BigDecimal;

/** A line-level credit or fee that contributes to the billing subtotal. */
public final class BillingAdjustment extends Charge {

    public enum Kind {
        MULTI_LINE_DISCOUNT("Multi-line discount", true),
        PROMO_CREDIT("Promotional credit", true),
        LATE_FEE("Late fee", false),
        SUBTOTAL_FLOOR("Subtotal floor", false);

        public final String label;
        public final boolean credit;

        Kind(String label, boolean credit) {
            this.label = label;
            this.credit = credit;
        }
    }

    private final Kind kind;

    public BillingAdjustment(Kind kind, BigDecimal amount) {
        super(kind.name().replace('_', '-'), amount);
        this.kind = kind;
    }

    public Kind getKind() {
        return kind;
    }

    @Override
    public BigDecimal signedAmount() {
        return kind.credit ? getAmount().negate() : getAmount();
    }

    @Override
    public <T> T accept(ChargeVisitor<T> visitor) {
        return visitor.visitBillingAdjustment(this);
    }
}
