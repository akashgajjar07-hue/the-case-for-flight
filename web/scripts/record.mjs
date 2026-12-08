// G7: six motion recordings plus one sheet of sampled frames per recording. Usage: node scripts/record.mjs <outDir> <base>
import { chromium } from "@playwright/test";
import { mkdirSync, renameSync, rmSync } from "node:fs";
import sharp from "sharp";

const [out, base] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ["--use-angle=metal", "--enable-gpu"] });
const shots = [];
const SIZE = { width: 1280, height: 800 };
async function record(name, route, script) {
  const context = await browser.newContext({ viewport: SIZE, recordVideo: { dir: `${out}/tmp`, size: SIZE } });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(base + route);
  await page.waitForSelector("html[data-ready]");
  const frames = [];
  const snap = async () => frames.push(await page.screenshot({ type: "png" }));
  await script(page, snap, (ms) => page.waitForTimeout(ms));
  const video = page.video();
  await context.close();
  renameSync(await video.path(), `${out}/${name}.webm`);
  const small = await Promise.all(frames.slice(0, 4).map((f) => sharp(f).resize(480).png().toBuffer()));
  await sharp({ create: { width: 480 * small.length + 8 * (small.length - 1), height: 300, channels: 3, background: "#b83a12" } })
    .composite(small.map((input, i) => ({ input, left: i * 488, top: 0 }))).png().toFile(`${out}/${name}-frames.png`);
  console.log(name, errors.join("|") || "ok");
}
const scrollTo = (page, sel) => page.evaluate((s) => document.querySelector(s).scrollIntoView({ behavior: "instant", block: "start" }), sel);
await record("1-home-parcel-test", "", async (p, snap, wait) => {
  await wait(250); await snap(); await wait(1500);
  await scrollTo(p, "#parcel-test"); await wait(700);
  await p.click('[data-guess="road"]'); await wait(450); await snap(); await wait(500); await snap(); await wait(2600); await snap();
  await p.click("#tab-courier"); await wait(600); await p.click('[data-guess="drone"]'); await wait(3500);
});
await record("2-drone-explode-select", "drone/", async (p, snap, wait) => {
  await scrollTo(p, ".exhibit-band"); await wait(600);
  await p.click("#activate"); await p.waitForSelector("html[data-viewer=ready]"); await wait(900); await snap();
  await p.click("#explode"); await wait(350); await snap(); await wait(1000); await snap();
  await p.click('#parts button[data-id="battery"]'); await wait(1400); await snap();
  await p.click("#reset"); await wait(1500);
});
await record("3-service-stepper", "drone/", async (p, snap, wait) => {
  await scrollTo(p, ".service"); await wait(700); await snap();
  for (let i = 0; i < 5; i++) { await p.click("#svc-next"); await wait(1100); if (i === 0 || i === 3 || i === 4) await snap(); }
});
await record("4-decision-lab", "decision/", async (p, snap, wait) => {
  await scrollTo(p, ".lab-band"); await wait(700); await snap();
  await p.check('#c-ed input[value="4"]', { force: true }); await wait(1200); await snap();
  await p.check('#c-road input[value="2"]', { force: true }); await wait(1200); await snap();
  await p.click("#fa-running"); await wait(150); await snap(); await wait(1200);
});
await record("5-weather-nofly", "weather/", async (p, snap, wait) => {
  await wait(600);
  for (const c of ["heat", "wind", "dust"]) { await p.check(`#conds input[value=${c}]`, { force: true }); await wait(1300); await snap(); }
  await scrollTo(p, "#no-fly"); await wait(700);
  for (const i of ["0", "1", "3"]) { await p.check(`#nf-days input[value="${i}"]`, { force: true }); await wait(900); }
  await snap();
});
await record("6-dispatch-board", "network/", async (p, snap, wait) => {
  await scrollTo(p, ".board-band"); await wait(600); await snap();
  await p.click('.speeds button:has-text("4")'); await p.click("#b-play"); await wait(2500); await snap(); await wait(2500); await snap(); await p.click("#b-play");
  await p.fill("#b-time", "780"); await wait(700); await p.locator("#b-tokens button").nth(6).click(); await wait(900); await snap();
});
rmSync(`${out}/tmp`, { recursive: true, force: true });
await browser.close();
