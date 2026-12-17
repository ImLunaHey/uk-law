import { test, expect } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { readFile } from "node:fs/promises";

test.use({ launchOptions: { executablePath: process.env.CHROME_BIN } });
for (const width of [1280, 375]) {
  test("browse the offline report at " + width, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(pathToFileURL("dist/index.html").href);
    await expect(page.locator(".entry")).toHaveCount(9);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: testInfo.outputPath("report.png") });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    await expect(page.getByRole("button", { name: "Confirmed 9" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await page.getByLabel("Finding type").selectOption("period");
    await expect(page.locator(".entry")).toHaveCount(2);
    await page.getByRole("searchbox").fill("2024/287");
    await page.locator(".entry").click();
    await expect(page.getByText("View published PDF")).toHaveAttribute(
      "href",
      "https://www.legislation.gov.uk/ssi/2024/287/pdfs/ssi_20240287_en.pdf",
    );
    await expect(page.getByText("View on legislation.gov.uk")).toHaveAttribute(
      "href",
      "https://www.legislation.gov.uk/ssi/2024/287",
    );
    const ready = page.waitForEvent("download");
    await page.getByText("Download CSV").click();
    const csv = await readFile(await (await ready).path(), "utf8");
    expect(csv).toContain("2024/287");
    expect(csv).not.toContain("2015/355");
    await page.getByRole("searchbox").fill("unmatchedterm");
    await page.getByText("Clear filters").click();
    await page.getByText("Methodology").click();
    await expect(page.getByRole("table")).toBeVisible();
    await page.getByText("Findings", { exact: true }).click();
    await expect(page.locator(".entry")).toHaveCount(9);
  });
}

test("sort the filtered list and CSV by document date", async ({ page }) => {
  await page.goto(pathToFileURL("dist/index.html").href);
  const sort = page.getByLabel("Sort by document date");
  await sort.selectOption("desc");
  await page.getByLabel("Finding type").selectOption("period");
  const dates = page.locator(".citation");
  await expect(dates.first()).toContainText("23 Oct 2024");
  await expect(dates.last()).toContainText("19 Oct 2015");
  const ready = page.waitForEvent("download");
  await page.getByText("Download CSV").click();
  const csv = await readFile(await (await ready).path(), "utf8");
  expect(csv).toContain("Document date");
  expect(csv.split("\r\n")[1]).toContain("2024-10-23");
  await sort.selectOption("asc");
  await expect(dates.first()).toContainText("19 Oct 2015");
  await sort.selectOption("desc");
  await sort.selectOption("");
  await expect(dates.first()).toContainText("19 Oct 2015");
});

test("show document coverage and distinguish source and target links", async ({ page }) => {
  await page.goto(pathToFileURL("dist/index.html").href);
  const progress = page.getByRole("progressbar");
  await expect(progress).toBeVisible();
  const [checked, linked] = await progress.evaluate((element) => {
    const meter = element as HTMLProgressElement;
    return [meter.value, meter.max];
  });
  expect(checked).toBeGreaterThan(0);
  expect(checked).toBeLessThanOrEqual(linked);
  await expect(page.locator(".coverage")).toContainText(
    ((100 * checked) / linked).toFixed(1) + "%",
  );
  await page.getByRole("button", { name: "All flags 1,860" }).click();
  await page.getByLabel("Finding type").selectOption("refs");
  await page.locator(".entry").first().click();
  await expect(page.getByText("Check cited provision", { exact: false })).toHaveAttribute(
    "href",
    /^https:\/\/www\.legislation\.gov\.uk\/(?!id\/)/,
  );
  await page.getByRole("searchbox").fill("asp/2026/17/schedule/2");
  await expect(page.locator(".entry").filter({ hasText: "50B" })).toHaveCount(0);
  await page.getByText("How we count").click();
  await expect(page.getByRole("table")).toBeVisible();
});

test("switch review status, reset filters and export the active view", async ({ page }) => {
  await page.goto(pathToFileURL("dist/index.html").href);
  const entries = page.locator(".entry");
  const exportRows = async () => {
    const ready = page.waitForEvent("download");
    await page.getByText("Download CSV").click();
    return readFile(await (await ready).path(), "utf8");
  };
  const verified = await exportRows();
  expect(verified.match(/Confirmed textual discrepancy/g)).toHaveLength(9);
  expect(verified.match(/\.pdf"/g)).toHaveLength(9);
  await page.getByRole("searchbox").fill("NISR 2021/3");
  await expect(entries).toHaveCount(1);
  await entries.click();
  await expect(page.getByText("View published PDF")).toHaveAttribute(
    "href",
    /nisr_20210003_en.pdf$/,
  );
  await page.getByRole("button", { name: "Unverified 645" }).click();
  await expect(page.getByRole("searchbox")).toHaveValue("");
  await expect(page.locator(".detail")).toHaveCount(0);
  await expect(entries).toHaveCount(10);
  await page.getByText("Next", { exact: true }).click();
  await expect(page.locator(".pagination")).toContainText("11–20 of 645");
  const candidates = await exportRows();
  expect(candidates.match(/"(Likely context issue|Unresolved)"/g)).toHaveLength(645);
  expect(candidates).not.toContain("Confirmed textual discrepancy");
  await page.getByLabel("Finding type").selectOption("refs");
  await page.getByRole("button", { name: "Confirmed 9" }).click();
  await expect(page.locator(".pagination")).toContainText("1–9 of 9");
  await expect(page.getByLabel("Finding type")).toHaveValue("");
  await page.getByRole("button", { name: "All flags 1,860" }).click();
  const all = await exportRows();
  expect(all).not.toContain('"Unreviewed"');
  expect(all.match(/"Explained"/g)).toHaveLength(1161);
  expect(all.match(/"Earlier date verified"/g)).toHaveLength(2);
  expect(all.match(/"Duplicate definition"/g)).toHaveLength(43);
});
