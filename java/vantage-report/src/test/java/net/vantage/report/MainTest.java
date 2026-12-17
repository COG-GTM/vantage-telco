package net.vantage.report;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import net.vantage.report.pipeline.SeedAccounts;

public class MainTest {

    @Rule
    public TemporaryFolder temp = new TemporaryFolder();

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

    @Test
    public void csvDiscoversAccountsWithoutSeedUsageOutsideTheCheckout() throws Exception {
        Path directory = temp.getRoot().toPath();
        Path seed = Files.createDirectories(directory.resolve("data/seed"));
        Files.copy(SeedAccounts.findSeedDirectory().resolve("accounts.json"), seed.resolve("accounts.json"));
        Path usage = directory.resolve("usage.csv");
        Files.writeString(usage, "account_id,device_uuid,period,usage_mb\n"
                + "VANTAGE-BILL-70000,test-device,2026-07,100\n");

        String java = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        Process process = new ProcessBuilder(java, "-cp", System.getProperty("java.class.path"),
                Main.class.getName(), "2026-07", usage.toString())
                .directory(directory.toFile()).redirectErrorStream(true).start();
        String report = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertEquals(report, 0, process.waitFor());
        assertTrue(report.contains("Invoices rendered: 1"));
    }
}
