import { expect, type Page } from "@playwright/test";

export const ROUTES = ["", "drone/", "decision/", "weather/", "network/", "evidence/", "summary/"];

/** Open a route, wait until its data has rendered, and collect console errors. */
export async function open(page: Page, route = "", width = 1440, height = width < 600 ? 844 : width < 1000 ? 1024 : 900) {
  const errors: string[] = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.setViewportSize({ width, height });
  await page.goto(`./${route}`);
  await expect(page.locator("html")).toHaveAttribute("data-ready", "true", { timeout: 30_000 });
  return errors;
}

/** Scroll the whole page so lazy sections render. */
export async function scrollThrough(page: Page) {
  const h = await page.evaluate(() => document.documentElement.scrollHeight);
  for (let y = 0; y < h; y += 600) { await page.evaluate((y) => scrollTo(0, y), y); await page.waitForTimeout(40); }
  await page.evaluate(() => scrollTo(0, 0));
  // let the browser repaint and recompute styles before anything reads them (Linux WebKit can lag behind a jump)
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
  await page.waitForTimeout(500);
}
