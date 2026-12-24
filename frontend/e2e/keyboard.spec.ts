import { test, expect } from "@playwright/test";
import { trackConsoleErrors } from "./helpers";

/** Keyboard navigation against the demo fixtures (see src/config/shortcuts.ts). */
test.skip(({ isMobile }) => isMobile, "keyboard flows need the desktop layout");

test("pages, months and rows are reachable without a mouse", async ({ page }) => {
  const errors = trackConsoleErrors(page);
  await page.goto("/demo/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  await page.keyboard.press("g");
  await page.keyboard.press("t");
  await expect(page.getByRole("heading", { level: 1, name: "Transactions" })).toBeVisible();

  await page.goBack();
  await expect(page.locator("aside nav button.font-medium")).toHaveText(/Journal/);
  await page.goForward();
  await expect(page.locator("aside nav button.font-medium")).toHaveText(/Transactions/);

  // A month picked here is still the month on the next page.
  await page.keyboard.press("[");
  await expect(page).toHaveURL(/month=2026-02/);
  await page.keyboard.press("g");
  await page.keyboard.press("s");
  await expect(page).toHaveURL(/\/demo\/summary\?month=2026-02/);
  await page.keyboard.press("g");
  await page.keyboard.press("t");

  await expect(page.locator("main [data-row]").first()).toBeVisible();
  await page.keyboard.press("j");
  await page.keyboard.press("j");
  await expect(page.locator("main [data-row]").nth(1)).toBeFocused();
  await page.keyboard.press("c");
  await expect(page.getByPlaceholder("Search categories...")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByPlaceholder("Search categories...")).toHaveCount(0);
  await page.keyboard.press("k");
  await expect(page.locator("main [data-row]").first()).toBeFocused();

  await page.keyboard.press("?");
  await expect(page.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);

  await page.keyboard.press("/");
  await expect(page.getByRole("combobox").last()).toBeFocused();

  expect(errors, `console errors:\n${errors.join("\n")}`).toEqual([]);
});
