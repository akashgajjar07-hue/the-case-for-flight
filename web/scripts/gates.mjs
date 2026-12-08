// G9 (copy) and G11 (transfer size): narrative text per page and bytes loaded, from the built site.
// Usage: node scripts/gates.mjs <base url> <out.json>
import { chromium } from "@playwright/test";
import { writeFileSync } from "node:fs";

const [base, out] = process.argv.slice(2);
const browser = await chromium.launch({ args: ["--use-angle=metal", "--enable-gpu"] });
const result = {};
for (const route of ["", "drone/", "decision/", "weather/", "network/", "evidence/", "summary/"]) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  let bytes = 0;
  await cdp.send("Network.enable");
  cdp.on("Network.loadingFinished", (e) => (bytes += e.encodedDataLength));
  await page.goto(base + route);
  await page.waitForSelector("html[data-ready]");
  await page.waitForLoadState("networkidle");
  const initial = bytes;
  const text = await page.$$eval("main p, main li, main dd", (els) => els
    .filter((e) => !e.closest("table, details, .legend, .status-chips, .reg, .toc, .cite, pre, .scroll-x, .next-band, .steps, .parts, noscript, [data-noclaim], .events, .memo, .note, .caption, .scope") && !e.querySelector("p, li, dl, ol, ul"))
    .map((e) => e.innerText.trim()).filter((t) => t.split(/\s+/).length >= 6));
  const everything = await page.locator("main").innerText();
  let activated = null;
  if (route === "drone/") {
    await page.click("#activate");
    await page.waitForSelector("html[data-viewer=ready]", { timeout: 60000 });
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(500);
    activated = bytes;
  }
  result[route || "home"] = { initialKB: Math.round(initial / 1024), activatedKB: activated && Math.round(activated / 1024), text, everything };
  await context.close();
}
writeFileSync(out, JSON.stringify(result));
await browser.close();
