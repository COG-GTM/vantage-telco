package net.vantage.report;

import static org.junit.Assert.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;

import org.junit.Test;

import net.vantage.report.pipeline.SeedAccounts;

public class MainTest {

    @Test
    public void explicitSeedDirectoryUsesJulyJsonWithoutAnExternalUsageCsv() {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        PrintStream original = System.out;
        try (PrintStream captured = new PrintStream(output, true, StandardCharsets.UTF_8)) {
            System.setOut(captured);
            Main.main(new String[] {"2026-07", "--seed-dir", SeedAccounts.findSeedDirectory().toString()});
        } finally {
            System.setOut(original);
        }
        String report = output.toString(StandardCharsets.UTF_8);
        assertTrue(report.contains("Invoices rendered: 200"));
        assertTrue(report.contains("Unlinked records:  1"));
    }
}
