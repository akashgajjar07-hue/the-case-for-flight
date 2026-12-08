// Full-page review captures with lazy sections rendered and the main interaction shown. Usage: node scripts/review-shots.mjs <dir> <base>
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
const [out, base] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const b = await chromium.launch({ args: ["--use-angle=metal", "--enable-gpu"] });
for (const w of [1440, 390]) for (const route of ["", "drone/", "decision/", "weather/", "network/", "evidence/"]) {
  const p = await b.newPage({ viewport: { width: w, height: w < 600 ? 844 : 900 }, reducedMotion: "reduce" });
  await p.goto(base + route);
  await p.waitForSelector("html[data-ready]");
  for (let y = 0; y < 20000; y += 600) { await p.evaluate((y) => scrollTo(0, y), y); await p.waitForTimeout(40); }
  if (route === "") await p.click('[data-guess="road"]');
  if (route === "network/") await p.fill("#b-time", "780");
  await p.evaluate(() => scrollTo(0, 0));
  await p.waitForTimeout(900);
  await p.screenshot({ path: `${out}/${route.replace("/", "") || "home"}-${w}.png`, fullPage: true, scale: "css" });
  await p.close();
}
await b.close();
