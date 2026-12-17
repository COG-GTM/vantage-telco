package net.vantage.report.rating;

import static org.junit.Assert.assertEquals;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.junit.Test;

import net.vantage.report.charge.BillingAdjustment;
import net.vantage.report.charge.Charge;
import net.vantage.report.charge.LoyaltyCredit;
import net.vantage.report.charge.OverageCharge;
import net.vantage.report.charge.PlanFeeCharge;
import net.vantage.report.charge.ProrationAdjustment;
import net.vantage.report.charge.TaxCharge;
import net.vantage.report.model.Invoice;
import net.vantage.report.model.UsageRecord;
import net.vantage.report.pipeline.SeedAccounts;

public class JulyBillingParityTest {
    private static final String PERIOD = "2026-07";

    @Test
    public void everyJulyAccountMatchesPython() throws Exception {
        Path seed = SeedAccounts.findSeedDirectory();
        List<UsageRecord> usage = SeedAccounts.loadUsage(seed);
        RatingEngine engine = new RatingEngine(SeedAccounts.load(seed));
        Map<String, Invoice> invoices = engine.buildInvoices(PERIOD, usage).stream()
                .collect(Collectors.toMap(invoice -> invoice.getAccount().getAccountId(), Function.identity()));
        List<UsageRecord> julyUsage = usage.stream().filter(row -> PERIOD.equals(row.getPeriod()))
                .collect(Collectors.toList());
        Map<String, Long> mediated = engine.mediate(julyUsage);

        assertEquals(1, engine.unlinked(julyUsage).size());
        assertEquals(200, invoices.size());
        try (BufferedReader fixture = new BufferedReader(new InputStreamReader(
                getClass().getResourceAsStream("/july-billing-parity.csv"), StandardCharsets.UTF_8))) {
            assertEquals("account_id,usage_mb,included_gb,overage_mb,overage_charges,plan_charge,line_discount,"
                    + "recurring,late_fee,subtotal,loyalty_discount,total_before_tax,promo_credit,suspension_credit,"
                    + "federal_tax_label,federal_tax,provincial_tax_label,provincial_tax,invoice_total",
                    fixture.readLine());
            for (String row; (row = fixture.readLine()) != null; ) {
                String[] fields = row.split(",");
                String id = fields[0];
                Invoice invoice = invoices.remove(id);
                List<Charge> charges = invoice.getCharges();
                long mb = mediated.get(id);
                int includedGb = invoice.getAccount().getIncludedGb();
                assertEquals(id + " period", PERIOD, invoice.getPeriod());
                assertEquals(id + " usage_mb", Long.parseLong(fields[1]), mb);
                assertEquals(id + " included_gb", Integer.parseInt(fields[2]), includedGb);
                assertEquals(id + " overage_mb", Long.parseLong(fields[3]), engine.overageMb(mb, includedGb));
                assertMoney(id, "overage", fields[4], signed(charges, OverageCharge.class));

                BigDecimal plan = signed(charges, PlanFeeCharge.class).add(signed(charges, ProrationAdjustment.class));
                BigDecimal line = adjustment(charges, BillingAdjustment.Kind.MULTI_LINE_DISCOUNT);
                assertMoney(id, "plan", fields[5], plan);
                assertMoney(id, "line discount", fields[6], line.negate());
                assertMoney(id, "recurring", fields[7], plan.add(line));
                assertMoney(id, "late fee", fields[8], adjustment(charges, BillingAdjustment.Kind.LATE_FEE));
                BigDecimal subtotal = charges.stream()
                        .filter(charge -> !(charge instanceof TaxCharge) && !(charge instanceof LoyaltyCredit))
                        .map(Charge::signedAmount).reduce(BigDecimal.ZERO, BigDecimal::add);
                assertMoney(id, "subtotal", fields[9], subtotal);
                assertMoney(id, "loyalty", fields[10],
                        signed(charges, LoyaltyCredit.class).negate());
                assertMoney(id, "invoice total excluding tax", fields[11],
                        invoice.total().subtract(signed(charges, TaxCharge.class)));
                assertMoney(id, "promo credit", fields[12],
                        adjustment(charges, BillingAdjustment.Kind.PROMO_CREDIT).negate());
                assertMoney(id, "suspension credit (not charged as an adjustment)", fields[13], BigDecimal.ZERO);
                List<TaxCharge> taxes = charges.stream().filter(TaxCharge.class::isInstance)
                        .map(TaxCharge.class::cast).collect(Collectors.toList());
                assertEquals(id + " tax line count", fields[16].isEmpty() ? 1 : 2, taxes.size());
                assertEquals(id + " federal tax label", fields[14], taxes.get(0).getKind().name());
                assertMoney(id, "federal tax", fields[15], taxes.get(0).getAmount());
                if (!fields[16].isEmpty()) {
                    assertEquals(id + " provincial tax label", fields[16], taxes.get(1).getKind().name());
                }
                assertMoney(id, "provincial tax", fields[17], taxes.size() == 2 ? taxes.get(1).getAmount() : BigDecimal.ZERO);
                assertMoney(id, "invoice total", fields[18], invoice.total());
            }
        }
        assertEquals("unexpected July accounts", 0, invoices.size());
    }

    private static void assertMoney(String id, String component, String expected, BigDecimal actual) {
        assertEquals(id + " " + component + " (actual: " + actual + ")", 0,
                new BigDecimal(expected).compareTo(actual));
    }

    private static BigDecimal signed(List<Charge> charges, Class<? extends Charge> type) {
        return charges.stream().filter(type::isInstance).map(Charge::signedAmount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private static BigDecimal adjustment(List<Charge> charges, BillingAdjustment.Kind kind) {
        return charges.stream().filter(BillingAdjustment.class::isInstance).map(BillingAdjustment.class::cast)
                .filter(charge -> charge.getKind() == kind).map(Charge::signedAmount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
