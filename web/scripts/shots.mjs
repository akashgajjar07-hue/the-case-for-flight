// Full-page review screenshots. Usage: node scripts/shots.mjs <outDir> <root url> <route,route> [widths] [browser]
import { chromium, webkit } from "@playwright/test";
import { mkdirSync } from "node:fs";

const [out, root, routes = "", widths = "1440,390", engine = "chromium"] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await (engine === "webkit" ? webkit : chromium).launch(engine === "webkit" ? {} : { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const problems = [];
for (const route of routes.split(",")) {
  for (const w of widths.split(",").map(Number)) {
    const page = await browser.newPage({ viewport: { width: w, height: w < 600 ? 844 : w < 1000 ? 1024 : 900 }, deviceScaleFactor: w < 600 ? 2 : 1, reducedMotion: "reduce" });
    page.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") problems.push(`${route}@${w} ${m.type()}: ${m.text()}`); });
    page.on("pageerror", (e) => problems.push(`${route}@${w} pageerror: ${e.message}`));
    page.on("response", (r) => { if (r.status() >= 400) problems.push(`${route}@${w} ${r.status()} ${r.url()}`); });
    await page.goto(root + route);
    await page.waitForSelector("html[data-ready]", { timeout: 30000 }).catch(() => problems.push(`${route}@${w} never ready`));
    await page.waitForTimeout(700);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    if (over > 0) problems.push(`${route}@${w} sideways scroll ${over}px`);
    await page.screenshot({ path: `${out}/${(route || "home").replace(/\//g, "") || "home"}-${w}.png`, fullPage: true, scale: "css" });
    await page.close();
  }
}
console.log(problems.join("\n") || "no problems");
await browser.close();
