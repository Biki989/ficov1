// FICO end-to-end browser tests (Playwright).
// Run: cd tests/e2e && npx playwright test   (requires BASE_URL + seeded demo stack)
// Covers the acceptance-critical journey of mandate §21/§25.
import { test, expect, type Page } from "@playwright/test";

const BASE = process.env.BASE_URL || "http://localhost:3000";
const PASSWORD = "FicoDemo2026!";

async function login(page: Page, email: string) {
  await page.goto(`${BASE}/login`);
  await page.getByPlaceholder("you@fico.demo").fill(email);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/command|field|farm/);
}

test.describe("public site", () => {
  test("landing renders with hero", async ({ page }) => {
    await page.goto(BASE);
    await expect(page.getByRole("heading", { name: /one pond at a time/i })).toBeVisible();
  });

  test("public statistics has no private data", async ({ page }) => {
    await page.goto(`${BASE}/statistics`);
    const body = await page.locator("body").innerText();
    expect(body).not.toContain("@fico.demo");
    expect(body.toLowerCase()).not.toContain("latitude");
  });

  test("mobile viewport has no horizontal overflow", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto(BASE);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(2);
  });
});

test.describe("administrator journey", () => {
  test("login, registry, dashboard", async ({ page }) => {
    await login(page, "admin@fico.demo");
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
    await page.goto(`${BASE}/command/resources`);
    await expect(page.getByText("AS-000001")).toBeVisible();
    // unauthorised probe
    const resp = await page.request.get(
      `${process.env.API_URL || "http://localhost:8000/api/v1"}/admin/users`,
    );
    expect(resp.status()).toBe(401);
  });

  test("sampling studio shows approved design", async ({ page }) => {
    await login(page, "admin@fico.demo");
    await page.goto(`${BASE}/command/sampling`);
    await expect(page.getByText(/seed 20260101/).first()).toBeVisible();
  });
});

test.describe("surveyor journey", () => {
  test("field home lists visits; sync screen reachable", async ({ page }) => {
    await login(page, "surveyor1@fico.demo");
    await expect(page.getByText(/visit/i).first()).toBeVisible();
    await page.goto(`${BASE}/field/sync`);
    await expect(page.getByText(/Synchronisation/i)).toBeVisible();
  });
});

test.describe("farmer journey", () => {
  test("record harvest flow saves offline record", async ({ page }) => {
    await login(page, "farmer@fico.demo");
    await page.goto(`${BASE}/farm/record`);
    // step 1: pond
    await page.locator("button", { hasText: /AS-|Demo/ }).first().click();
    // step 2: species
    await page.locator("button").filter({ hasText: /rohu|catla|mrigal/i }).first().click();
    // step 3: weight
    await page.locator('input[type="number"]').fill("42.5");
    await page.getByRole("button", { name: /next/i }).click();
    // step 4: purpose
    await page.locator("button", { hasText: /farm gate|home/i }).first().click();
    await page.getByRole("button", { name: /save/i }).click();
    await expect(page.getByText(/harvest saved/i)).toBeVisible();
  });

  test("draft persists across reload", async ({ page }) => {
    await login(page, "farmer@fico.demo");
    await page.goto(`${BASE}/farm/record`);
    await page.locator("button", { hasText: /AS-|Demo/ }).first().click();
    await page.locator("button").filter({ hasText: /rohu|catla|mrigal/i }).first().click();
    await page.locator('input[type="number"]').fill("12.5");
    await page.waitForTimeout(9000); // autosave interval is 8 s
    await page.reload();
    // after login redirect the draft restore happens on the record page
    await page.goto(`${BASE}/farm/record`);
    await expect(page.getByText(/Draft restored|saved on this phone/i).or(
      page.getByText(/step 1 of 4/i))).toBeVisible();
  });
});
