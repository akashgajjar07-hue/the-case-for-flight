// Local review captures of the two 3D exhibits. Usage: node scripts/atmos-shots.mjs <outDir> [url-base]
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const out = process.argv[2];
const root = process.argv[3] ?? "http://localhost:5273/the-case-for-flight/atmos";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: "chromium", args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const logs = [];
async function open(path, viewport, extra = {}) {
  const page = await browser.newPage({ viewport, ...extra });
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) logs.push(`${path} ${m.type()}: ${m.text()}`); });
  page.on("pageerror", (e) => logs.push(`${path} pageerror: ${e.message}`));
  page.on("response", (r) => { if (r.status() >= 400) logs.push(`${path} ${r.status()} ${r.url()}`); });
  await page.goto(`${root}/${path}`);
  await page.waitForSelector("html[data-ready]", { timeout: 30000 }).catch(() => logs.push(`${path}: never ready`));
  await page.waitForTimeout(800);
  return page;
}
for (const [tag, viewport] of [["desktop", { width: 1440, height: 900 }], ["phone", { width: 375, height: 812 }]]) {
  const d = await open("drone/", viewport);
  await d.screenshot({ path: `${out}/drone_${tag}.png` });
  await d.locator("#stage").screenshot({ path: `${out}/drone_${tag}_stage.png` });
  await d.click("#explode");
  await d.waitForTimeout(1500);
  await d.locator("#stage").screenshot({ path: `${out}/drone_${tag}_exploded.png` });
  await d.click('#parts button[data-id="battery"]');
  await d.waitForTimeout(500);
  await d.screenshot({ path: `${out}/drone_${tag}_selected.png`, fullPage: tag === "phone" });
  console.log(tag, "overflow", await d.evaluate(() => document.documentElement.scrollWidth - innerWidth));
  await d.close();
  const b = await open("bay/", viewport);
  await b.screenshot({ path: `${out}/bay_${tag}_start.png` });
  await b.click('[data-guess="road"]');
  await b.waitForSelector("html[data-revealed=van]", { timeout: 15000 });
  await b.waitForTimeout(1600);
  await b.screenshot({ path: `${out}/bay_${tag}_van.png`, fullPage: true });
  await b.click('[data-case="courier"]');
  await b.waitForTimeout(500);
  await b.locator("#stage").screenshot({ path: `${out}/bay_${tag}_courier_start.png` });
  await b.click('[data-guess="drone"]');
  await b.waitForSelector("html[data-revealed=courier]", { timeout: 15000 });
  await b.waitForTimeout(1600);
  await b.screenshot({ path: `${out}/bay_${tag}_courier.png`, fullPage: true });
  console.log(tag, "overflow", await b.evaluate(() => document.documentElement.scrollWidth - innerWidth));
  if (tag === "desktop") console.log(await b.evaluate(() => { const g = window.__atmos.stage.renderer.getContext(); const i = g.getExtension("WEBGL_debug_renderer_info"); return i ? g.getParameter(i.UNMASKED_RENDERER_WEBGL) : "unknown"; }));
  await b.close();
}
console.log(logs.join("\n") || "no console errors or warnings");
await browser.close();
