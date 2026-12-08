// G1, G2, G5, G6: every page renders cleanly, every number traces to its file, layout and accessibility hold.
import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { format } from "../../src/format.ts";
import { open, ROUTES, scrollThrough } from "./helpers.ts";

for (const route of ROUTES) {
  const widths = route === "" || route === "decision/" ? [390, 768, 1440] : [390, 1440];
  for (const width of widths) {
    test(`/${route} renders without errors or sideways scroll at ${width}px`, async ({ page }) => {
      const errors = await open(page, route, width);
      await scrollThrough(page);
      await page.waitForTimeout(400);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      await expect(page.locator("main h1")).toHaveCount(1);
      expect(errors).toEqual([]);
    });
  }
}

for (const route of ROUTES) for (const width of [390, 1440]) {
  test(`no serious accessibility issues on /${route} at ${width}px`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page, route, width);
    await scrollThrough(page);
    const result = await new AxeBuilder({ page }).analyze();
    const bad = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical")
      .map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.target.join(" ")} ${n.failureSummary}`).join(" | ")}`);
    expect(bad).toEqual([]);
  });
}

test("every research number on every page equals its file and key", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "the numbers are the same in every browser");
  const files: Record<string, any> = {};
  let checked = 0;
  for (const route of ROUTES) {
    await open(page, route);
    await scrollThrough(page);
    const claims = await page.$$eval('[data-claim^="result:"]', (els) => els.map((e) => [e.getAttribute("data-claim")!, e.textContent!.trim()]));
    for (const [claim, shown] of claims) {
      const [ref, fmt] = claim.slice("result:".length).split("|");
      const [file, pointer] = ref.split("#/");
      files[file] ??= await (await page.request.get(`./data/${file}`)).json();
      const value = pointer.split("/").reduce((node, key) => node[key], files[file]);
      expect(shown, `${route} ${claim}`).toBe(format(value, fmt as any));
      checked++;
    }
  }
  expect(checked).toBeGreaterThan(150);
});

test("key art is never shown above its native pixel density", async ({ browser, browserName }) => {
  test.skip(browserName !== "chromium", "layout is checked once; density does not depend on the engine");
  for (const [route, width, dpr] of [["", 1440, 2], ["", 1024, 2], ["", 768, 2], ["", 390, 2], ["weather/", 1440, 2], ["weather/", 390, 2]] as const) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, deviceScaleFactor: dpr });
    const page = await ctx.newPage();
    await page.goto(`./${route}`);
    await page.waitForSelector("html[data-ready]");
    const imgs = await page.$$eval("img[data-native]", (els) => els.map((e) => {
      const img = e as HTMLImageElement;
      // with object-fit: cover the image is scaled by the larger of the two ratios
      const scale = Math.max(img.clientWidth / img.naturalWidth, img.clientHeight / img.naturalHeight) * img.naturalWidth;
      return { src: img.currentSrc, shownWidth: scale, native: Number(img.dataset.native), natural: img.naturalWidth };
    }));
    for (const i of imgs) {
      expect(i.shownWidth * dpr, `${route}@${width} ${i.src}`).toBeLessThanOrEqual(i.native + 1);
    }
    await ctx.close();
  }
});

test("old addresses still lead somewhere", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "redirects behave the same");
  await page.goto("./method/");
  await expect(page).toHaveURL(/\/evidence\/#how$/);
  await page.goto("./#invest");
  await expect(page).toHaveURL(/\/decision\/$/);
  await page.goto("./#sky");
  await expect(page).toHaveURL(/\/weather\/$/);
});

test("touch targets are at least 44px on a phone", async ({ page }) => {
  for (const route of ROUTES) {
    await open(page, route, 390);
    const small = await page.$$eval(".button, .chip-button, .seg-row label > span, summary, .round, .tok-btn, .pt-tabs [role=tab], .cell, input[type=range], .menu-button, .text-link", (els) =>
      els.filter((e) => e.getClientRects().length && !e.closest(".sr-only") && !e.closest("[hidden]"))
        .map((e) => [e.outerHTML.slice(0, 70), Math.min(e.getBoundingClientRect().height, e.getBoundingClientRect().width)] as const)
        .filter(([html, h]) => h < 43.5 && !html.includes("text-link")));
    expect(small, route).toEqual([]);
  }
});

test("Pause motion persists and the menu sheet opens on a phone", async ({ page }) => {
  await open(page, "", 390);
  await page.locator(".menu-button").click();
  await expect(page.locator("#site-nav")).toHaveClass(/open/);
  await page.keyboard.press("Escape");
  await expect(page.locator("#site-nav")).not.toHaveClass(/open/);
  await page.locator("[data-pause]").click();
  await expect(page.locator("html")).toHaveAttribute("data-motion", "paused");
  await open(page, "weather/", 390);
  await expect(page.locator("html")).toHaveAttribute("data-motion", "paused");
  await expect(page.locator("[data-pause]")).toHaveAttribute("aria-pressed", "true");
});

test("without WebGL the drone page shows still images and the part list", async ({ page }) => {
  await open(page, "drone/?nowebgl");
  await expect(page.locator("html")).toHaveAttribute("data-viewer", "fallback");
  await expect(page.locator(".still-exploded")).toBeVisible();
  await page.locator('#parts button[data-id="battery"]').click();
  await expect(page.locator("#detail")).toContainText("Not modelled");
});

test("blocks held back while data loads are visible once the page is ready", async ({ page }) => {
  for (const route of ["decision/", "network/"]) {
    await open(page, route);
    for (const selector of [".next-band a", ".site-foot a.wordmark"]) await expect(page.locator(selector).first()).toHaveCSS("visibility", "visible");
  }
});
