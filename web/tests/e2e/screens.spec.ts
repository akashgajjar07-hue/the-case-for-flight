/** Saves screenshots at three widths for visual review (results/ is not published, except the README image). */
import { test } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { open, WIDTHS } from "./helpers.ts";

test("screenshots for review", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium" || !process.env.SCREENS, "run with SCREENS=<folder>");
  const out = process.env.SCREENS!;
  mkdirSync(out, { recursive: true });
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of WIDTHS) {
    await open(page, "", width);
    await page.screenshot({ path: `${out}/home-${width}.png`, fullPage: true });
    for (const id of ["parcel", "invest", "changes", "sky", "fleet", "replay", "evidence"])
      await page.locator(`#${id}`).screenshot({ path: `${out}/${id}-${width}.png` });
    await page.evaluate(() => scrollTo(0, 0));
    await page.screenshot({ path: `${out}/fold-${width}.png` });
    await open(page, "method/", width);
    await page.screenshot({ path: `${out}/method-${width}.png`, fullPage: true });
  }
});
