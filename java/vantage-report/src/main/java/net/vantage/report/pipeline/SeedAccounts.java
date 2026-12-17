package net.vantage.report.pipeline;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

import net.vantage.report.io.FlatJsonReader;
import net.vantage.report.model.Account;
import net.vantage.report.model.UsageRecord;

/** The same local seed files read by app/billing. */
public final class SeedAccounts {

    private static final BigDecimal LEGACY_TAX_PCT = new BigDecimal("6.25");

    private SeedAccounts() {
        throw new AssertionError("no instances");
    }

    public static List<Account> load() {
        return load(findSeedDirectory(false));
    }

    public static List<Account> load(Path directory) {
        return read(directory.resolve("accounts.json")).stream()
                .map(row -> new Account(
                        row.get("account_id"), row.get("legal_name"), row.get("plan_code"),
                        Integer.parseInt(row.get("included_gb")), new BigDecimal(row.get("loyalty_discount_pct")),
                        LEGACY_TAX_PCT, new BigDecimal(row.get("plan_monthly_fee")),
                        new BigDecimal(value(row, "previous_plan_fee", "0")),
                        Integer.parseInt(value(row, "plan_change_day", "0")),
                        Integer.parseInt(value(row, "line_count", "1")),
                        new BigDecimal(value(row, "prior_balance", "0")), date(row, "prior_due_date"),
                        new BigDecimal(value(row, "promo_credit_amount", "0")), date(row, "promo_issued_on")))
                .collect(Collectors.toUnmodifiableList());
    }

    public static List<UsageRecord> loadUsage(Path directory) {
        return read(directory.resolve("usage.json")).stream()
                .map(row -> new UsageRecord(value(row, "account_id", ""), row.get("device_uuid"),
                        row.get("period"), Long.parseLong(row.get("usage_mb"))))
                .collect(Collectors.toUnmodifiableList());
    }

    public static Path findSeedDirectory() {
        return findSeedDirectory(true);
    }

    public static Path findSeedDirectory(boolean requireUsage) {
        for (Path parent = Path.of("").toAbsolutePath(); parent != null; parent = parent.getParent()) {
            Path seed = parent.resolve("data/seed");
            if (Files.isRegularFile(seed.resolve("accounts.json"))
                    && (!requireUsage || Files.isRegularFile(seed.resolve("usage.json")))) {
                return seed;
            }
        }
        throw new IllegalStateException("data/seed not found; run inside the repo or pass --seed-dir <directory>");
    }

    private static List<Map<String, String>> read(Path path) {
        try {
            return FlatJsonReader.read(path);
        } catch (IOException e) {
            throw new UncheckedIOException("could not read " + path, e);
        }
    }

    private static LocalDate date(Map<String, String> row, String field) {
        String value = value(row, field, "");
        return value.isEmpty() ? null : LocalDate.parse(value);
    }

    private static String value(Map<String, String> row, String field, String defaultValue) {
        return Objects.requireNonNullElse(row.get(field), defaultValue);
    }
}
