import { expect, type Page } from "@playwright/test";

export const WIDTHS = [360, 768, 1280];

/** Open a route, wait until every figure has rendered, and collect console errors. */
export async function open(page: Page, route = "", width = 1280) {
  const errors: string[] = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.setViewportSize({ width, height: 900 });
  await page.goto(`./${route}`);
  await expect(page.locator("html")).toHaveAttribute("data-ready", "true", { timeout: 30_000 });
  return errors;
}
