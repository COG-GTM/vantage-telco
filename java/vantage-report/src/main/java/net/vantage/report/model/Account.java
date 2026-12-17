package net.vantage.report.model;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

/**
 * A billing account as stored in the {@code accounts} collection.
 *
 * <p>Written as a plain immutable value class: constructor, getters, equals,
 * hashCode and toString are all maintained by hand.
 */
public final class Account {

    private final String accountId;
    private final String legalName;
    private final String planCode;
    private final int includedGb;
    private final BigDecimal loyaltyDiscountPct;
    private final String province;
    private final BigDecimal monthlyFee;
    private final BigDecimal previousMonthlyFee;
    private final int planChangeDay;
    private final int lineCount;
    private final BigDecimal priorBalance;
    private final LocalDate priorDueDate;
    private final BigDecimal promoCreditAmount;
    private final LocalDate promoIssuedOn;

    public Account(
            String accountId,
            String legalName,
            String planCode,
            int includedGb,
            BigDecimal loyaltyDiscountPct,
            String province,
            BigDecimal monthlyFee,
            BigDecimal previousMonthlyFee,
            int planChangeDay,
            int lineCount,
            BigDecimal priorBalance,
            LocalDate priorDueDate,
            BigDecimal promoCreditAmount,
            LocalDate promoIssuedOn) {
        this.accountId = Objects.requireNonNull(accountId, "accountId");
        this.legalName = Objects.requireNonNull(legalName, "legalName");
        this.planCode = Objects.requireNonNull(planCode, "planCode");
        if (includedGb < 0) {
            throw new IllegalArgumentException("includedGb must not be negative: " + includedGb);
        }
        this.includedGb = includedGb;
        this.loyaltyDiscountPct = Objects.requireNonNull(loyaltyDiscountPct, "loyaltyDiscountPct");
        this.province = Objects.requireNonNull(province, "province");
        this.monthlyFee = Objects.requireNonNull(monthlyFee, "monthlyFee");
        this.previousMonthlyFee = Objects.requireNonNull(previousMonthlyFee, "previousMonthlyFee");
        this.planChangeDay = planChangeDay;
        this.lineCount = lineCount;
        this.priorBalance = Objects.requireNonNull(priorBalance, "priorBalance");
        this.priorDueDate = priorDueDate;
        this.promoCreditAmount = Objects.requireNonNull(promoCreditAmount, "promoCreditAmount");
        this.promoIssuedOn = promoIssuedOn;
    }

    public String getAccountId() {
        return accountId;
    }

    public String getLegalName() {
        return legalName;
    }

    public String getPlanCode() {
        return planCode;
    }

    public int getIncludedGb() {
        return includedGb;
    }

    public BigDecimal getLoyaltyDiscountPct() {
        return loyaltyDiscountPct;
    }

    public String getProvince() {
        return province;
    }

    public BigDecimal getMonthlyFee() {
        return monthlyFee;
    }

    public BigDecimal getPreviousMonthlyFee() {
        return previousMonthlyFee;
    }

    public int getPlanChangeDay() {
        return planChangeDay;
    }

    public int getLineCount() {
        return lineCount;
    }

    public BigDecimal getPriorBalance() {
        return priorBalance;
    }

    public LocalDate getPriorDueDate() {
        return priorDueDate;
    }

    public BigDecimal getPromoCreditAmount() {
        return promoCreditAmount;
    }

    public LocalDate getPromoIssuedOn() {
        return promoIssuedOn;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Account)) {
            return false;
        }
        Account that = (Account) other;
        return includedGb == that.includedGb
                && accountId.equals(that.accountId)
                && legalName.equals(that.legalName)
                && planCode.equals(that.planCode)
                && loyaltyDiscountPct.compareTo(that.loyaltyDiscountPct) == 0
                && province.equals(that.province)
                && monthlyFee.compareTo(that.monthlyFee) == 0
                && previousMonthlyFee.compareTo(that.previousMonthlyFee) == 0
                && planChangeDay == that.planChangeDay
                && lineCount == that.lineCount
                && priorBalance.compareTo(that.priorBalance) == 0
                && Objects.equals(priorDueDate, that.priorDueDate)
                && promoCreditAmount.compareTo(that.promoCreditAmount) == 0
                && Objects.equals(promoIssuedOn, that.promoIssuedOn);
    }

    @Override
    public int hashCode() {
        return Objects.hash(accountId, legalName, planCode, includedGb);
    }

    @Override
    public String toString() {
        return "Account{"
                + "accountId=" + accountId
                + ", legalName=" + legalName
                + ", planCode=" + planCode
                + ", includedGb=" + includedGb
                + ", loyaltyDiscountPct=" + loyaltyDiscountPct
                + ", province=" + province
                + '}';
    }
}
