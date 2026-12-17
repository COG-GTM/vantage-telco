package net.vantage.report;

import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;
import java.util.stream.Collectors;

import net.vantage.report.io.CsvUsageReader;
import net.vantage.report.model.Invoice;
import net.vantage.report.model.UsageRecord;
import net.vantage.report.pipeline.BatchRunner;
import net.vantage.report.pipeline.SeedAccounts;
import net.vantage.report.rating.RatingEngine;
import net.vantage.report.report.ReportRenderer;

/**
 * Entry point: renders a billing cycle to stdout.
 *
 * <pre>
 *   java -jar vantage-report.jar 2026-07 [usage.csv] [data/seed]
 *   java -jar vantage-report.jar 2026-07 --seed-dir /path/to/data/seed
 * </pre>
 *
 * <p>With no CSV argument the authoritative seed usage is used.
 */
public final class Main {

    private Main() {
        throw new AssertionError("no instances");
    }

    public static void main(String[] args) {
        String period = args.length > 0 ? args[0] : "2026-07";
        boolean seedOnly = args.length > 1 && "--seed-dir".equals(args[1]);
        if (seedOnly && args.length != 3) {
            throw new IllegalArgumentException("--seed-dir requires a seed directory");
        }
        boolean useCsv = args.length > 1 && !seedOnly;
        Path seedDirectory = args.length > 2 ? Paths.get(args[2]) : SeedAccounts.findSeedDirectory(!useCsv);
        CsvUsageReader reader = new CsvUsageReader();

        List<UsageRecord> usage;
        if (useCsv) {
            Path path = Paths.get(args[1]);
            usage = reader.readFile(path);
        } else {
            usage = SeedAccounts.loadUsage(seedDirectory);
        }
        usage = usage.stream().filter(record -> record.getPeriod().equals(period)).collect(Collectors.toList());

        RatingEngine engine = new RatingEngine(SeedAccounts.load(seedDirectory));
        List<Invoice> invoices = engine.buildInvoices(period, usage);
        List<UsageRecord> unlinked = engine.unlinked(usage);

        ReportRenderer renderer = new ReportRenderer();
        BatchRunner runner = new BatchRunner(renderer);
        try {
            for (String rendered : runner.renderAll(invoices)) {
                System.out.println(rendered);
            }
        } finally {
            runner.close();
        }

        System.out.println(renderer.renderCycleSummary(period, invoices, unlinked));
    }
}
