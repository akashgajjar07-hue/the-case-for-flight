// Layout, console, link, clipping, touch and image-density checks on the built site (preview server on 4173).
// Writes full-page screenshots to private/atmosphere/final_shots/v12/<engine>/.
import { mkdirSync } from "node:fs";
import { chromium, webkit } from "@playwright/test";

const BASE = process.env.LIVE_URL ?? "http://localhost:4173/the-case-for-flight/";
const ROUTES = ["", "drone/", "decision/", "weather/", "network/", "evidence/", "summary/"];
const problems = [];
const links = new Set();
for (const [engine, type] of [["chromium", chromium], ["webkit", webkit]]) {
  const browser = await type.launch();
  const out = `../private/atmosphere/final_shots/v12/${process.env.LIVE_URL ? "live-" : ""}${engine}`;
  mkdirSync(out, { recursive: true });
  for (const [w, h] of [[390, 844], [1440, 900], [768, 1024]]) {
    const context = await browser.newContext({ viewport: { width: w, height: h }, reducedMotion: "reduce", hasTouch: w < 600 });
    for (const route of w === 768 ? ["", "decision/"] : ROUTES) {
      const page = await context.newPage();
      const where = `${engine} ${w} /${route}`;
      page.on("console", (m) => m.type() === "error" && problems.push(`${where} console: ${m.text()}`));
      page.on("pageerror", (e) => problems.push(`${where} error: ${e.message}`));
      page.on("response", (r) => r.status() >= 400 && problems.push(`${where} HTTP ${r.status()} ${r.url()}`));
      await page.goto(BASE + route);
      await page.waitForSelector("html[data-ready]");
      const height = await page.evaluate(() => document.documentElement.scrollHeight);
      for (let y = 0; y < height; y += 500) { await page.evaluate((y) => scrollTo(0, y), y); await page.waitForTimeout(40); }
      await page.waitForTimeout(500);
      const found = await page.evaluate(() => {
        const out = [];
        if (document.documentElement.scrollWidth > innerWidth) out.push(`horizontal scroll ${document.documentElement.scrollWidth}`);
        const seen = (e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && getComputedStyle(e).visibility !== "hidden" && !e.closest(".sr-only, [hidden], details:not([open]), .site-nav, svg"); };
        for (const e of document.querySelectorAll("main :is(p, li, th, td, h1, h2, h3, h4, b, span, button, dt, dd, label, a)"))
          if (!e.children.length && e.textContent.trim() && seen(e) && !e.closest(".scroll-x") && e.clientWidth && e.scrollWidth > e.clientWidth + 1) out.push(`clipped: ${e.textContent.trim().slice(0, 40)}`);
        // axis and cell labels that sit side by side must not collide
        for (const sel of [".sp-axis span", "table.mh thead th", ".months-axis span", ".mh-scale li", ".g-hours i"]) {
          const boxes = [...document.querySelectorAll(sel)].filter(seen).map((e) => { const range = document.createRange(); range.selectNodeContents(e); return range.getBoundingClientRect(); }).filter((r) => r.width);
          for (let i = 1; i < boxes.length; i++) if (boxes[i].left < boxes[i - 1].right - 0.5 && Math.abs(boxes[i].top - boxes[i - 1].top) < 4) { out.push(`labels collide: ${sel}`); break; }
        }
        for (const img of document.querySelectorAll("img[data-native]"))
          if (img.getBoundingClientRect().width * Math.min(devicePixelRatio, 2) > Number(img.dataset.native) + 1) out.push(`upscaled art ${img.currentSrc.split("/").pop()}`);
        return out;
      });
      problems.push(...found.map((f) => `${where} ${f}`));
      for (const href of await page.$$eval("a[href]", (as) => as.map((a) => a.href))) if (href.startsWith(BASE)) links.add(href);
      if (route !== "summary/") await page.screenshot({ path: `${out}/${route.replace("/", "") || "home"}-${w}.png`, fullPage: true });
      if (w < 600) {
        // touch: the main controls answer a tap
        const tap = async (selector, check) => { await page.locator(selector).first().tap(); await page.waitForTimeout(150); if (!(await page.evaluate(check))) problems.push(`${where} tap ${selector} did nothing`); };
        if (route === "") await tap('.pt-tabs [data-case="courier"]', () => document.querySelector(".pt").dataset.case === "courier");
        if (route === "weather/") {
          await tap('#mh-station input[value="OMAL"]', () => document.querySelector("#mh-scope").textContent.startsWith("Al Ain"));
          await tap('#mh-env input[value="permissive"]', () => document.querySelector("#mh-scope").textContent.includes("Tolerant"));
          await tap("#record summary", () => document.querySelector("#record").open);
        }
        if (route === "decision/") await tap('#c-ed input[value="0"]', () => document.documentElement.dataset.verdict === "NO_PARCELS");
        if (route === "network/") await tap("#b-fwd", () => document.documentElement.dataset.boardTime === "555");
      }
      await page.close();
    }
    await context.close();
  }
  await browser.close();
}
const browser = await chromium.launch();
const page = await browser.newPage();
for (const href of links) {
  const url = new URL(href);
  const res = await page.goto(href);
  if (res && res.status() >= 400) problems.push(`link ${href} -> ${res.status()}`);
  if (url.hash) { await page.waitForTimeout(300); if (!(await page.evaluate((id) => !!document.getElementById(id), url.hash.slice(1)))) problems.push(`missing anchor ${href}`); }
}
await browser.close();
console.log(`${links.size} internal links checked`);
console.log(problems.length ? problems.join("\n") : "release checks: no problems");
