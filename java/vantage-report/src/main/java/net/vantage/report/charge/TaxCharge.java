package net.vantage.report.charge;

import java.math.BigDecimal;
import java.util.Objects;

/** One jurisdictional sales tax line. */
public final class TaxCharge extends Charge {

    public enum Kind {
        GST("5"), HST("13"), PST("7"), QST("9.975");

        private final BigDecimal ratePct;

        Kind(String ratePct) {
            this.ratePct = new BigDecimal(ratePct);
        }

        public BigDecimal getRatePct() {
            return ratePct;
        }
    }

    private final Kind kind;
    private final BigDecimal taxableBase;

    public TaxCharge(Kind kind, BigDecimal taxableBase, BigDecimal amount) {
        super("TAX", amount);
        this.kind = Objects.requireNonNull(kind, "kind");
        this.taxableBase = Objects.requireNonNull(taxableBase, "taxableBase");
    }

    public Kind getKind() {
        return kind;
    }

    public BigDecimal getTaxableBase() {
        return taxableBase;
    }

    @Override
    public BigDecimal signedAmount() {
        return getAmount();
    }

    @Override
    public <T> T accept(ChargeVisitor<T> visitor) {
        return visitor.visitTax(this);
    }
}
