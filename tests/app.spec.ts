import { expect, test } from "@playwright/test";

test("landing opens a real paired preview and the inspector", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Know what moves/ })).toBeVisible();
  await expect(page.locator(".lab-compare li").first()).toBeVisible({ timeout: 20000 });
  await page.screenshot({ path: "data/screenshots/landing-desktop.png", fullPage: true });
  await page.getByRole("link", { name: "Compare search engines" }).click();
  await expect(page.getByRole("heading", { name: "Search inspector" })).toBeVisible();
  await page.locator(".example-list button").first().click();
  await expect(page.getByRole("heading", { name: "Lexical V1" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Hybrid V2" })).toBeVisible();
  await page.locator(".ranking summary").first().click();
  await expect(page.getByText(/Matched terms/).first()).toBeVisible();
  await page.screenshot({ path: "data/screenshots/inspector-desktop.png", fullPage: true });
});

test("storefront search, details, demo bag and empty results", async ({ page }) => {
  await page.goto("/store");
  await page.getByRole("button", { name: "mechanical keyboard", exact: true }).click();
  await expect(page.locator(".product-grid button").first()).toBeVisible({ timeout: 20000 });
  await page.locator(".product-grid button").first().click();
  await expect(page.getByRole("heading", { name: "Product details" })).toBeVisible();
  await page.getByRole("button", { name: "Add to demo bag" }).click();
  await page.getByRole("button", { name: "Close dialog" }).click();
  await page.getByRole("button", { name: /Demo bag/ }).click();
  await expect(page.getByRole("button", { name: "Remove" })).toBeVisible();
  await page.getByRole("button", { name: "Remove" }).click();
  await expect(page.getByText("Your bag is empty")).toBeVisible();
  await page.getByRole("button", { name: "Close dialog" }).click();
  await page.screenshot({ path: "data/screenshots/store-desktop.png", fullPage: true });
  await page.getByRole("textbox", { name: "Search products" }).fill("qzvxqzvxqzvxqzvxqzvx");
  await page.getByRole("textbox", { name: "Search products" }).press("Enter");
  await expect(page.getByText("No matching products")).toBeVisible({ timeout: 20000 });
});

test("merchant navigation and real native metadata", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.getByText("Local workspace")).toBeVisible();
  await expect(page.getByText("Catalog products")).toBeVisible();
  await page.screenshot({ path: "data/screenshots/dashboard-desktop.png", fullPage: true });
  for (const section of ["Traffic replay", "Native experiments", "Regression radar", "Release control", "Merchant catalog", "Methodology", "Workspace settings"]) {
    await page.getByRole("link", { name: section, exact: true }).first().click();
    await expect(page.getByRole("heading", { name: section, exact: true })).toBeVisible();
    if (section === "Native experiments") {
      const native = await (await page.request.get("/api/intent/experiments")).json();
      const review = await (await page.request.get("/api/intent/release")).json();
      if (native.environments.some((environment: { url?: string }) => environment.url)) {
        await expect(page.getByRole("link", { name: "Open in Flagsmith" }).first()).toBeVisible();
      } else {
        await expect(page.getByText("Native results pending").first()).toBeVisible();
      }
      if (review.primary_evidence) {
        const recommendation = page.getByRole("region", { name: "INTENT release recommendation" });
        await expect(recommendation.getByRole("heading", { name: review.recommendation })).toBeVisible();
        await expect(recommendation.getByText("Global rollout threshold")).toBeVisible();
        await expect(recommendation.getByRole("img")).toHaveCount(1);
      }
      await page.screenshot({ path: "data/screenshots/experiments-desktop.png", fullPage: true });
    }
    if (section === "Regression radar") {
      await expect(page.getByRole("heading", { name: "Exact-match change by query cohort" })).toBeVisible();
      await page.screenshot({ path: "data/screenshots/radar-desktop.png", fullPage: true });
    }
  }
});

test("mobile navigation and meaningful service error", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await expect(page.getByRole("link", { name: "Search inspector" })).toBeVisible();
  await page.getByRole("link", { name: "Search inspector" }).click();
  await expect(page.getByRole("heading", { name: "Search inspector" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Judged training queries" })).toBeVisible();
  await page.locator(".example-list button").first().click();
  await expect(page.getByRole("heading", { name: "Hybrid V2" })).toBeVisible();
  expect(await page.locator("body").evaluate(body => body.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: "data/screenshots/inspector-mobile.png", fullPage: true });
  await page.route("**/api/intent/catalog?*", route => route.fulfill({ status: 503, json: { detail: "Local test service unavailable." } }));
  await page.goto("/catalog");
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Local test service unavailable.");
});

test("catalog rejects an unauthorized import", async ({ page }) => {
  await page.goto("/catalog");
  await page.getByLabel("Catalog CSV").setInputFiles({ name: "products.csv", mimeType: "text/csv", buffer: Buffer.from("product_id,title\nmerchant-e2e-test,Demo") });
  await page.getByLabel("Local administrator token").fill("invalid");
  await page.getByRole("button", { name: "Import products" }).click();
  await expect(page.getByText("A local administrator credential is required.")).toBeVisible();
});
