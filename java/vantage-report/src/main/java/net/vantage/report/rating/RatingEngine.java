package net.vantage.report.rating;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

import net.vantage.report.charge.BillingAdjustment;
import net.vantage.report.charge.Charge;
import net.vantage.report.charge.LoyaltyCredit;
import net.vantage.report.charge.OverageCharge;
import net.vantage.report.charge.PlanFeeCharge;
import net.vantage.report.charge.ProrationAdjustment;
import net.vantage.report.charge.TaxCharge;
import net.vantage.report.model.Account;
import net.vantage.report.model.Invoice;
import net.vantage.report.model.UsageRecord;
import net.vantage.report.util.Money;
import net.vantage.report.util.Pair;

/**
 * Rates mediated usage into invoices.
 *
 * <p>Usage is rated in whole or partial gigabytes and loyalty is based on the subtotal.
 */
public final class RatingEngine {

    public static final BigDecimal OVERAGE_RATE_PER_GB = new BigDecimal("10.00");
    public static final long MB_PER_GB = 1024L;

    private static final MathContext BILLING_PRECISION = new MathContext(28, RoundingMode.HALF_EVEN);
    private static final BigDecimal LATE_FEE_PCT = new BigDecimal("1.5");
    private static final int BILLING_MONTH_DAYS = 30;

    private final Map<String, Account> accountsById;

    public RatingEngine(List<Account> accounts) {
        Map<String, Account> byId = new LinkedHashMap<String, Account>();
        for (Account account : accounts) {
            byId.put(account.getAccountId(), account);
        }
        this.accountsById = Collections.unmodifiableMap(byId);
    }

    public long overageMb(long usageMb, int includedGb) {
        long includedMb = includedGb * MB_PER_GB;
        long overage = usageMb - includedMb;
        return overage > 0L ? overage : 0L;
    }

    public BigDecimal rateOverage(long usageMb, int includedGb) {
        return overageCharge(overageGb(usageMb, includedGb));
    }

    private static long overageGb(long usageMb, int includedGb) {
        long roundedGb = usageMb / MB_PER_GB + (usageMb % MB_PER_GB == 0 ? 0L : 1L);
        return Math.max(roundedGb - includedGb, 0L);
    }

    private static BigDecimal overageCharge(long overageGb) {
        return BigDecimal.valueOf(overageGb).multiply(OVERAGE_RATE_PER_GB);
    }

    /** Sums usage per account, dropping records that have no billing account. */
    public Map<String, Long> mediate(List<UsageRecord> records) {
        Map<String, Long> totals = new LinkedHashMap<String, Long>();
        for (UsageRecord record : records) {
            if (!accountsById.containsKey(record.getAccountId())) {
                continue;
            }
            Long current = totals.get(record.getAccountId());
            long updated = (current == null ? 0L : current.longValue()) + record.getUsageMb();
            totals.put(record.getAccountId(), Long.valueOf(updated));
        }
        return totals;
    }

    /** Usage that could not be attached to any account, newest first. */
    public List<UsageRecord> unlinked(List<UsageRecord> records) {
        List<UsageRecord> orphans = records.stream()
                .filter(record -> !accountsById.containsKey(record.getAccountId()))
                .collect(Collectors.toList());
        Collections.sort(orphans, new Comparator<UsageRecord>() {
            @Override
            public int compare(UsageRecord left, UsageRecord right) {
                int byPeriod = right.getPeriod().compareTo(left.getPeriod());
                if (byPeriod != 0) {
                    return byPeriod;
                }
                return left.getAccountId().compareTo(right.getAccountId());
            }
        });
        return orphans;
    }

    public Optional<Account> findAccount(String accountId) {
        return Optional.ofNullable(accountsById.get(accountId));
    }

    public Invoice buildInvoice(String accountId, String period, long usageMb) {
        Account account = findAccount(accountId)
                .orElseThrow(() -> new IllegalArgumentException("no such account: " + accountId));

        List<Charge> charges = new ArrayList<Charge>();
        BigDecimal monthlyFee = account.getMonthlyFee();
        BigDecimal displayedFee = roundInvoiceLine(monthlyFee);
        charges.add(new PlanFeeCharge(account.getPlanCode(), displayedFee));

        long overage = overageGb(usageMb, account.getIncludedGb());
        BigDecimal overageCharge = overageCharge(overage);
        if (overage > 0L) {
            charges.add(new OverageCharge(overage, OVERAGE_RATE_PER_GB, overageCharge));
        }

        YearMonth cycle = YearMonth.parse(period);
        int oldDays = account.getPlanChangeDay() <= 0 ? 0
                : Math.min(account.getPlanChangeDay() - 1, BILLING_MONTH_DAYS);
        int newDays = BILLING_MONTH_DAYS - oldDays;
        BigDecimal planCharge = roundInvoiceLine(proratedPart(account.getPreviousMonthlyFee(), oldDays)
                .add(proratedPart(monthlyFee, newDays)));
        BigDecimal delta = planCharge.subtract(displayedFee);
        if (delta.signum() != 0) {
            charges.add(new ProrationAdjustment(oldDays, BILLING_MONTH_DAYS, delta.signum() < 0, delta.abs()));
        }

        int linePct = account.getLineCount() >= 10 ? 10 : account.getLineCount() >= 3 ? 5 : 0;
        BigDecimal lineDiscount = roundInvoiceLine(percent(planCharge, BigDecimal.valueOf(linePct)));
        addAdjustment(charges, BillingAdjustment.Kind.MULTI_LINE_DISCOUNT, lineDiscount);

        BigDecimal lateFee = BigDecimal.ZERO;
        if (account.getPriorBalance().signum() > 0 && account.getPriorDueDate() != null
                && ChronoUnit.DAYS.between(account.getPriorDueDate(), cycle.atDay(1)) > 10) {
            lateFee = roundInvoiceLine(percent(account.getPriorBalance(), LATE_FEE_PCT));
            addAdjustment(charges, BillingAdjustment.Kind.LATE_FEE, lateFee);
        }

        BigDecimal promo = BigDecimal.ZERO;
        if (account.getPromoCreditAmount().signum() > 0 && account.getPromoIssuedOn() != null
                && cycle.equals(YearMonth.from(account.getPromoIssuedOn()))) {
            promo = roundInvoiceLine(account.getPromoCreditAmount());
            addAdjustment(charges, BillingAdjustment.Kind.PROMO_CREDIT, promo);
        }

        // Suspensions are billed in full; there is no partial-month credit.
        BigDecimal unboundedSubtotal = planCharge.subtract(lineDiscount, BILLING_PRECISION)
                .add(overageCharge, BILLING_PRECISION).add(lateFee, BILLING_PRECISION)
                .subtract(promo, BILLING_PRECISION);
        BigDecimal subtotal = unboundedSubtotal.max(BigDecimal.ZERO);
        addAdjustment(charges, BillingAdjustment.Kind.SUBTOTAL_FLOOR, subtotal.subtract(unboundedSubtotal));

        BigDecimal loyalty = roundInvoiceLine(percent(subtotal, account.getLoyaltyDiscountPct()));
        String province = account.getProvince().toUpperCase(Locale.ROOT);
        addTax(charges, "ON".equals(province) ? TaxCharge.Kind.HST : TaxCharge.Kind.GST, subtotal);
        BigDecimal provincialBase = subtotal.subtract(loyalty).max(BigDecimal.ZERO);
        if ("BC".equals(province)) {
            addTax(charges, TaxCharge.Kind.PST, provincialBase);
        } else if ("QC".equals(province)) {
            addTax(charges, TaxCharge.Kind.QST, provincialBase);
        }
        if (loyalty.signum() != 0) {
            charges.add(new LoyaltyCredit(account.getLoyaltyDiscountPct(), loyalty));
        }

        return new Invoice(account, period, charges);
    }

    private static void addTax(List<Charge> charges, TaxCharge.Kind kind, BigDecimal base) {
        charges.add(new TaxCharge(kind, base, roundInvoiceLine(percent(base, kind.getRatePct()))));
    }

    private static BigDecimal proratedPart(BigDecimal monthlyFee, int activeDays) {
        double amount = monthlyFee.doubleValue() / BILLING_MONTH_DAYS * activeDays;
        return Money.round(BigDecimal.valueOf(Math.floor(amount * 100.0 + 0.5) / 100.0));
    }

    static BigDecimal roundInvoiceLine(BigDecimal amount) {
        return BigDecimal.valueOf(Math.floor(amount.doubleValue() * 100.0 + 0.5)).movePointLeft(2).setScale(2);
    }

    private static BigDecimal percent(BigDecimal amount, BigDecimal pct) {
        return amount.multiply(pct, BILLING_PRECISION).movePointLeft(2);
    }

    private static void addAdjustment(List<Charge> charges, BillingAdjustment.Kind kind, BigDecimal amount) {
        if (amount.signum() != 0) {
            charges.add(new BillingAdjustment(kind, amount));
        }
    }

    /** Invoices for every account with mediated usage, ordered by account id. */
    public List<Invoice> buildInvoices(String period, List<UsageRecord> records) {
        Map<String, Long> totals = mediate(records.stream()
                .filter(record -> record.getPeriod().equals(period))
                .collect(Collectors.toList()));
        List<Pair<String, Long>> ordered = totals.entrySet().stream()
                .map(entry -> Pair.of(entry.getKey(), entry.getValue()))
                .sorted(new Comparator<Pair<String, Long>>() {
                    @Override
                    public int compare(Pair<String, Long> left, Pair<String, Long> right) {
                        return left.getFirst().compareTo(right.getFirst());
                    }
                })
                .collect(Collectors.toList());

        List<Invoice> invoices = new ArrayList<Invoice>();
        for (Pair<String, Long> entry : ordered) {
            invoices.add(buildInvoice(entry.getFirst(), period, entry.getSecond().longValue()));
        }
        return Collections.unmodifiableList(invoices);
    }
}
