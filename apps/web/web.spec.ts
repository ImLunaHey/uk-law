import { test, expect } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { readFile } from "node:fs/promises";

test.use({ launchOptions: { executablePath: process.env.CHROME_BIN } });
for (const width of [1280, 375]) {
  test("browse the offline report at " + width, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(pathToFileURL("dist/index.html").href);
    await expect(page.locator(".entry")).toHaveCount(10);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: testInfo.outputPath("report.png") });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    await page.getByText("Next", { exact: true }).click();
    await expect(page.locator(".pagination")).toContainText("11–20");
    await page.getByLabel("Finding type").selectOption("period");
    await expect(page.locator(".entry")).toHaveCount(2);
    await page.getByRole("searchbox").fill("2024/287");
    await page.locator(".entry").click();
    await expect(page.locator(".detail a")).toHaveAttribute(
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
    await expect(page.locator(".entry")).toHaveCount(10);
  });
}

test("sort the filtered list and CSV by document date", async ({ page }) => {
  await page.goto(pathToFileURL("dist/index.html").href);
  const sort = page.getByLabel("Sort by document date");
  await page.getByText("Next", { exact: true }).click();
  await sort.selectOption("desc");
  await expect(page.locator(".pagination")).toContainText("1–10 of");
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
