// Screenshots of named sections at phone and desktop width, after animations settle, with a quick axe run.
// usage: node scripts/section-shots.mjs <route> <name=selector[|clickSelector]> ...
import { mkdirSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { chromium } from "@playwright/test";

const [route, ...parts] = process.argv.slice(2);
const out = "../private/atmosphere/final_shots/v12";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
for (const [w, h] of [[390, 844], [1440, 900]]) {
  const context = await browser.newContext({ viewport: { width: w, height: h } });
  const page = await context.newPage();
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`http://localhost:4173/the-case-for-flight/${route === "home" ? "" : route}`);
  await page.waitForSelector("html[data-ready]");
  for (const part of parts) {
    const [name, rest] = part.split(/=(.*)/s);
    const [selector, click] = rest.split("|");
    const el = page.locator(selector).first();
    await el.scrollIntoViewIfNeeded();
    if (click) await page.locator(click).first().click();
    await page.waitForTimeout(2600);
    await el.screenshot({ path: `${out}/${name}-${w}.png` });
  }
  const axe = await new AxeBuilder({ page }).analyze();
  const bad = axe.violations.filter((v) => ["serious", "critical"].includes(v.impact)).map((v) => `${v.id}: ${v.nodes.map((n) => n.target).slice(0, 3)}`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  console.log(w, "axe", bad.length ? bad : "ok", "overflow", overflow, "errors", errors.length ? errors : "none");
  await context.close();
}
await browser.close();
