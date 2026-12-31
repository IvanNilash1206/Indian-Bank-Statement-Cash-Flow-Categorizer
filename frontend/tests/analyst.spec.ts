import { test, expect } from "@playwright/test";
import path from "node:path";
test("synthetic analyst workflow, correction history, and mobile layout", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Your cash-flow workspace" }),
  ).toBeVisible();
  await page
    .locator("input[type=file]")
    .setInputFiles(
      path.resolve("../backend/tests/fixtures/issue_bearing_statement.csv"),
    );
  await expect(
    page.getByRole("heading", {
      name: "issue_bearing_statement.csv",
      exact: true,
    }),
  ).toBeVisible({ timeout: 30000 });
  await page.getByRole("button", { name: /Issues \(/ }).click();
  await page.getByLabel("Severity", { exact: true }).selectOption("error");
  await expect(page.getByText(/missing required field/i).first()).toBeVisible();
  await page
    .getByRole("button", { name: "Inspect source row 3", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Raw source row" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Source row 3 · invalid" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Raw source row" }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Close source" }).click();
  await expect(
    page.getByRole("button", { name: "Inspect source row 3", exact: true }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Transactions", exact: true }).click();
  await page.getByLabel("Direction", { exact: true }).selectOption("debit");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await page.getByLabel("Search this page").fill("NONEXISTENT-SYNTHETIC");
  await expect(page.getByText("No rows match this view.")).toBeVisible();
  await page.getByLabel("Search this page").fill("");
  await page.getByLabel("Direction", { exact: true }).selectOption("");
  const row = page.locator("tbody tr").first();
  await row.getByText("Interpretation details", { exact: true }).click();
  await row
    .getByText("Review category / correction history", { exact: true })
    .click();
  await row
    .getByLabel("Candidate category")
    .selectOption("refund_reversal_candidate");
  await row
    .getByLabel("Reason for correction")
    .fill("Synthetic end-to-end correction review");
  await row.getByRole("button", { name: "Save category correction" }).click();
  await expect(
    page.getByText("Category correction saved.", { exact: false }),
  ).toBeVisible({ timeout: 30000 });
  await expect(page.locator("tbody tr").first()).toContainText(
    "Possible refund or reversal",
  );
  const revised = page.locator("tbody tr").first();
  await revised.getByText("Interpretation details", { exact: true }).click();
  await revised
    .getByText("Review category / correction history", { exact: true })
    .click();
  await revised
    .getByRole("button", { name: "Load correction history" })
    .click();
  await expect(revised.getByText(/local_developer/)).toBeVisible();
  await expect(revised.locator("article")).toContainText(
    "Synthetic end-to-end correction review",
  );
  await page.screenshot({
    path: "test-results/analyst-correction-history.png",
    fullPage: true,
  });
  await page
    .getByRole("navigation", { name: "Main navigation" })
    .getByRole("link", { name: "About us" })
    .click();
  await page
    .getByRole("navigation", { name: "Main navigation" })
    .getByRole("link", { name: "Workspace" })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "issue_bearing_statement.csv",
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Indicators", exact: true }).click();
  const metric = page
    .locator("details.metric")
    .filter({ hasText: "Cash withdrawal share" });
  await metric.locator("summary").click();
  await metric
    .getByRole("button", { name: /Inspect .* evidence rows/ })
    .click();
  await expect(
    page.getByRole("region", { name: "Metric evidence" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close evidence" }).click();
  await expect(
    page
      .getByRole("navigation", { name: "Statements", exact: true })
      .getByRole("button")
      .first(),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/analyst-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.getByRole("button", { name: "Upload statement" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "test-results/analyst-mobile.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});
test("malformed synthetic upload gives a recoverable error", async ({
  page,
}) => {
  await page.goto("/");
  await page.locator("input[type=file]").setInputFiles({
    name: "invalid-synthetic.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("wrong,header\na,b\n"),
  });
  await expect(page.getByRole("alert")).toContainText("Missing required CSV");
  await page
    .locator("input[type=file]")
    .setInputFiles(
      path.resolve("../backend/tests/fixtures/clean_statement.csv"),
    );
  await expect(
    page.getByRole("heading", { name: "clean_statement.csv", exact: true }),
  ).toBeVisible({ timeout: 30000 });
});

test("empty statement list and failed-list recovery are explicit", async ({
  page,
}) => {
  let failed = true;
  await page.route("**/api/v1/statements?*", async (route) => {
    if (failed)
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          message: "Synthetic service unavailable",
          request_id: "synthetic-request",
        }),
      });
    else
      await route.fulfill({
        contentType: "application/json",
        body: JSON.stringify({ total: 0, limit: 20, offset: 0, items: [] }),
      });
  });
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText(
    "Synthetic service unavailable",
  );
  await expect(page.getByText("No imports yet.", { exact: false })).toHaveCount(
    0,
  );
  failed = false;
  await page.getByRole("button", { name: "Refresh statement data" }).click();
  await expect(
    page.getByText("No imports yet.", { exact: false }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("non-JSON API proxy failure offers a useful recovery message", async ({
  page,
}) => {
  await page.route("**/api/v1/statements?*", (route) =>
    route.fulfill({
      status: 502,
      contentType: "text/plain",
      body: "Synthetic proxy unavailable",
    }),
  );
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText(
    "unreadable response (HTTP 502)",
  );
  await expect(
    page.getByRole("button", { name: "Refresh statement data" }),
  ).toBeVisible();
});

test("About us explains the project and usage with working navigation", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "See the bigger financial picture." }),
  ).toBeVisible();
  await expect(
    page.getByText("Loading saved statements...", { exact: true }),
  ).toHaveCount(0, { timeout: 20000 });
  await page.screenshot({
    path: "test-results/workspace-welcome.png",
    fullPage: true,
  });
  await page
    .getByRole("navigation", { name: "Main navigation" })
    .getByRole("link", { name: "About us" })
    .click();
  await expect(page).toHaveURL(/\/about$/);
  await expect(
    page.getByRole("heading", {
      name: "A clearer picture behind every statement.",
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Your first statement, step by step." }),
  ).toBeVisible();
  await expect(page.locator(".shell")).toBeHidden();
  await page.screenshot({
    path: "test-results/about-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "test-results/about-mobile.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Ready? Open the workspace" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.locator("#main")).toBeFocused();
  await expect(
    page.getByRole("button", { name: "Upload your practice CSV" }),
  ).toBeVisible();
  await page.goBack();
  await expect(
    page.getByRole("heading", {
      name: "A clearer picture behind every statement.",
    }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", {
      name: "A clearer picture behind every statement.",
    }),
  ).toBeVisible();
  const download = await page.request.get("/synthetic_six_months.csv");
  expect(download.ok()).toBeTruthy();
});

test("reference-led dashboard shows actual six-month analysis and chart evidence", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Explore sample analysis", exact: true })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "synthetic_six_months.csv",
      exact: true,
    }),
  ).toBeVisible({ timeout: 30000 });
  await expect(page.locator(".balance-strip")).toContainText("₹ 60,000.00");
  await expect(page.locator(".balance-strip")).toContainText("₹ 27,000.00");
  await expect(page.locator(".balance-strip")).toContainText("25.00%");
  await expect(page.locator(".chart-month")).toHaveCount(6);
  await expect(
    page.getByText("Loading saved statements...", { exact: true }),
  ).toHaveCount(0, { timeout: 20000 });
  await page.screenshot({
    path: "test-results/finance-dashboard-desktop.png",
    fullPage: true,
  });
  await page
    .getByRole("button", {
      name: "2026-01 money in 60000.00 money out 38000.00",
      exact: true,
    })
    .click();
  await expect(
    page.getByRole("region", { name: "Metric evidence" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close evidence" }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "test-results/finance-dashboard-mobile.png",
    fullPage: true,
  });
  await page.getByRole('button',{name:'Dashboard',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Your cash-flow workspace',exact:true})).toBeVisible();
  await expect(page.getByRole('region',{name:'Metric evidence'})).toHaveCount(0);
  await expect(page.getByRole('heading',{name:'synthetic_six_months.csv',exact:true})).toHaveCount(0);
});
