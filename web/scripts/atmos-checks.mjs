// Behaviour checks and measurements for the two exhibits, run against a built copy.
// Usage: node scripts/atmos-checks.mjs <outDir> <url-base>
import { chromium } from "@playwright/test";
import { mkdirSync, renameSync, writeFileSync } from "node:fs";
import sharp from "sharp";

const [out, root] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: "chromium", args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const results = [], measure = {}, errors = [];
const check = (name, ok, detail = "") => results.push({ name, ok: !!ok, detail: String(detail) });

async function open(path, options = {}, query = "") {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, ...options });
  const page = await context.newPage();
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(`${path}: ${m.text()}`); });
  page.on("pageerror", (e) => errors.push(`${path}: ${e.message}`));
  page.on("response", (r) => { if (r.status() >= 400) errors.push(`${path}: ${r.status()} ${r.url()}`); });
  await page.goto(`${root}/${path}${query}`);
  await page.waitForSelector("html[data-ready]", { timeout: 30000 });
  await page.waitForTimeout(500);
  return { page, context };
}
const wait = (page, ms) => page.waitForTimeout(ms);

// ---------------- drone ----------------
{
  const { page, context } = await open("drone/");
  const state = () => page.evaluate(() => ({ amount: window.__atmos.getAmount(), selected: window.__atmos.getSelected(), ...window.__atmos.camera() }));
  const positions = () => page.evaluate(() => [...window.__atmos.groups.values()].flatMap((g) => g.position.toArray()));
  const start = await positions();
  check("nine named parts load from the compressed model", (await page.evaluate(() => window.__atmos.groups.size)) === 9);
  check("rotor blades are present and placed", await page.evaluate(() => { let n = 0, bad = 0; window.__atmos.groups.get("rotors").traverse((o) => { if (o.isMesh) n++; if (o.position.toArray().some(Number.isNaN)) bad++; }); return n >= 4 && !bad; }));
  for (let i = 0; i < 6; i++) { await page.click(i % 2 ? "#assemble" : "#explode"); await wait(page, 1150); }
  const end = await positions();
  check("six explode and assemble toggles leave no drift", Math.max(...start.map((v, i) => Math.abs(v - end[i]))) < 1e-6);
  const t0 = Date.now();
  await page.click("#explode");
  await page.waitForFunction(() => window.__atmos.getAmount() === 1);
  measure.explodeMs = Date.now() - t0;
  check("explode takes about 0.8 to 1.1 seconds", measure.explodeMs > 750 && measure.explodeMs < 1300, `${measure.explodeMs} ms`);
  await page.locator("#separation").fill("40");
  check("separation slider sets the amount directly", (await state()).amount === 0.4);
  await page.click("#reset");
  await wait(page, 1200);
  check("reset returns to assembled, angle view, nothing selected", await state().then((s) => s.amount === 0 && s.selected === null && Math.abs(s.azimuth + 32) < 0.5 && Math.abs(s.zoom - 1) < 0.01));

  const box = await page.locator("#stage canvas").boundingBox();
  const at = await page.evaluate(() => window.__atmos.screenOf("shell"));
  await page.mouse.click(box.x + at.x, box.y + at.y);
  await wait(page, 300);
  check("clicking the aircraft selects the part under the pointer", (await state()).selected === "shell", (await state()).selected);
  check("selection is labelled and described", (await page.locator("#tag").textContent()) === "Top cover" && (await page.locator("#detail h2").textContent()) === "Top cover");

  const before = await state();
  await page.mouse.move(box.x + 100, box.y + 100);
  await page.mouse.wheel(0, 400);
  await wait(page, 400);
  check("plain scrolling moves the page, not the model", (await page.evaluate(() => scrollY)) > 0 && Math.abs((await state()).zoom - before.zoom) < 1e-6);
  await page.evaluate(() => scrollTo(0, 0));
  await wait(page, 200);
  // headless Chromium does not put the held key on synthetic wheel input, so the event is sent with ctrlKey set
  await page.locator("#stage canvas").dispatchEvent("wheel", { deltaY: -300, ctrlKey: true, bubbles: true, cancelable: true });
  await wait(page, 300);
  check("Ctrl or Command + scroll zooms", (await state()).zoom < before.zoom);

  const drag = async () => { const b = await page.locator("#stage canvas").boundingBox(); await page.mouse.move(b.x + 200, b.y + 200); await page.mouse.down(); await page.mouse.move(b.x + 420, b.y + 230, { steps: 8 }); await page.mouse.up(); await wait(page, 200); };
  const still = await state();
  await drag();
  check("dragging does nothing before 'Explore the model'", Math.abs((await state()).azimuth - still.azimuth) < 1e-6);
  await page.click("#activate");
  await drag();
  check("dragging turns the model once active", Math.abs((await state()).azimuth - still.azimuth) > 5);
  await page.keyboard.press("Escape");
  check("Escape leaves explore mode", await page.locator("#activate").isVisible());
  await page.locator("#stage canvas").focus();
  const k = await state();
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("+");
  check("keyboard turns and zooms", (await state()).azimuth !== k.azimuth && (await state()).zoom < k.zoom);
  await page.locator('#parts button[data-id="cargo"]').focus();
  await page.keyboard.press("Enter");
  check("part list works from the keyboard", (await state()).selected === "cargo");

  await wait(page, 600);
  const frames = await page.evaluate(() => window.__atmos.stage.stats.frames);
  await wait(page, 1500);
  check("nothing renders while idle", (await page.evaluate(() => window.__atmos.stage.stats.frames)) === frames);
  await context.close();
}

// load, first render, frame cost
for (const [label, options, throttle] of [["desktop", {}, 1], ["phoneEmulation", { viewport: { width: 375, height: 812 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true }, 4]]) {
  for (const path of ["drone/", "bay/"]) {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, ...options });
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    if (throttle > 1) await cdp.send("Emulation.setCPUThrottlingRate", { rate: throttle });
    let bytes = 0;
    await cdp.send("Network.enable");
    cdp.on("Network.loadingFinished", (e) => (bytes += e.encodedDataLength));
    await page.goto(`${root}/${path}`);
    await page.waitForSelector("html[data-ready]", { timeout: 60000 });
    await wait(page, 800);
    const m = await page.evaluate(async (isDrone) => {
      const s = window.__atmos.stage;
      const first = performance.getEntriesByName("exhibit-drawn")[0].startTime; // navigation to first drawn model
      s.stats.frameMs.length = 0;
      if (isDrone) { document.querySelector("#explode").click(); await new Promise((r) => setTimeout(r, 1100)); document.querySelector("#assemble").click(); await new Promise((r) => setTimeout(r, 1100)); }
      else { document.querySelector('[data-guess="road"]').click(); await new Promise((r) => setTimeout(r, 3200)); }
      const moving = [...s.stats.frameMs].sort((a, b) => a - b);
      const gl = s.renderer.getContext(), cost = [], px = new Uint8Array(4);
      for (let i = 0; i < 60; i++) {
        s.camera.position.applyAxisAngle({ x: 0, y: 1, z: 0 }, 0.01);
        s.camera.lookAt(0, 0, 0);
        const t = performance.now();
        s.renderer.render(s.scene, s.camera);
        gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); // waits for the GPU
        cost.push(performance.now() - t);
      }
      cost.sort((a, b) => a - b);
      const at = (list, q) => +list[Math.min(list.length - 1, Math.floor(list.length * q))].toFixed(1);
      return { modelDrawnMs: Math.round(first), animationFrameMs: { median: at(moving, 0.5), p95: at(moving, 0.95), frames: moving.length }, renderCostMs: { median: at(cost, 0.5), p95: at(cost, 0.95) },
        drawCalls: s.renderer.info.render.calls, triangles: s.renderer.info.render.triangles, geometries: s.renderer.info.memory.geometries, textures: s.renderer.info.memory.textures, pixelRatio: s.renderer.getPixelRatio() };
    }, path === "drone/");
    measure[`${path.slice(0, -1)}_${label}`] = { transferKB: Math.round(bytes / 1024), ...m };
    await context.close();
  }
}

// reduced motion, touch, fallback, small screens
{
  const { page, context } = await open("bay/", { reducedMotion: "reduce" });
  const t0 = Date.now();
  await page.click('[data-guess="road"]');
  await page.waitForSelector("html[data-revealed=van]");
  check("reduced motion shows the final bay state at once", Date.now() - t0 < 500 && (await page.locator("#ledger li.shown").count()) === 3, `${Date.now() - t0} ms`);
  await context.close();
}
{
  const { page, context } = await open("bay/");
  const text = () => page.locator("#ledger").innerText();
  await page.click('[data-guess="drone"]');
  await page.waitForSelector("html[data-revealed=van]", { timeout: 15000 });
  await wait(page, 1400);
  check("ordinary case reads AED 2, AED 23, pay AED 21", /AED 2\b/.test(await text()) && (await text()).includes("AED 23") && (await text()).includes("Pay AED 21"));
  check("the van still goes with nine parcels", await page.evaluate(() => window.__atmos.state().rack === 9 && window.__atmos.state().vanVisible && window.__atmos.state().labels.van.includes("9")));
  await page.click('[data-case="courier"]');
  await page.click('[data-guess="drone"]');
  await page.waitForSelector("html[data-revealed=courier]", { timeout: 15000 });
  await wait(page, 1400);
  check("dedicated case reads AED 60, AED 23, save AED 37", (await text()).includes("AED 60") && (await text()).includes("Save AED 37"));
  check("courier trip is marked cancelled", await page.evaluate(() => window.__atmos.state().labels.courier.includes("cancelled")));
  check("illustration label is shown", (await page.locator("body").innerText()).includes("Arithmetic illustration · fixed ownership costs excluded"));
  // changing case mid-animation must not leak the old verdict
  await page.click('[data-case="van"]');
  await page.click('[data-guess="road"]');
  await wait(page, 300);
  await page.click('[data-case="courier"]');
  await wait(page, 2500);
  check("switching case mid-play clears the old ledger", (await page.locator("#ledger li.shown").count()) === 0);
  await context.close();
}
for (const width of [360, 390, 768]) {
  for (const path of ["drone/", "bay/"]) {
    const { page, context } = await open(path, { viewport: { width, height: 780 }, hasTouch: true });
    const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    check(`${path} has no sideways scroll at ${width}px`, over <= 0, over);
    if (path === "drone/" && width === 360) {
      await page.locator("#stage").screenshot({ path: `${out}/drone_360.png` });
      const cdp = await context.newCDPSession(page);
      await page.tap("#activate");
      const b = await page.locator("#stage canvas").boundingBox();
      const cx = b.x + b.width / 2, cy = b.y + b.height / 2, z0 = await page.evaluate(() => window.__atmos.camera().zoom);
      const points = (d) => [{ x: cx - d, y: cy, id: 1 }, { x: cx + d, y: cy, id: 2 }];
      await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: points(40) });
      for (let d = 50; d <= 120; d += 10) await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: points(d) });
      await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      await wait(page, 300);
      check("two-finger pinch zooms (emulated touch)", (await page.evaluate(() => window.__atmos.camera().zoom)) < z0);
    }
    await context.close();
  }
}
for (const path of ["drone/", "bay/"]) {
  const { page, context } = await open(path, {}, "?nowebgl");
  const ok = await page.evaluate(() => [...document.querySelectorAll("#stage img")].length > 0 && [...document.querySelectorAll("#stage img")].every((i) => i.complete && i.naturalWidth > 0));
  check(`${path} shows still images without WebGL`, ok);
  await context.close();
}

// ---------------- recordings ----------------
async function record(name, path, script) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, recordVideo: { dir: `${out}/tmpvideo`, size: { width: 1280, height: 900 } } });
  const page = await context.newPage();
  await page.goto(`${root}/${path}`);
  await page.waitForSelector("html[data-ready]");
  await wait(page, 900);
  await script(page);
  const video = page.video();
  await context.close();
  renameSync(await video.path(), `${out}/${name}.webm`);
}
await record("loading-bay", "bay/", async (page) => {
  await page.evaluate(() => scrollTo({ top: 150, behavior: "smooth" }));
  await wait(page, 900);
  await page.click('[data-guess="drone"]');
  await wait(page, 5200);
  await page.click('[data-case="courier"]');
  await wait(page, 1500);
  await page.click('[data-guess="drone"]');
  await wait(page, 5200);
});
await record("drone-explode-select", "drone/", async (page) => {
  await page.evaluate(() => scrollTo({ top: 190, behavior: "smooth" }));
  await wait(page, 900);
  await page.click("#activate");
  const b = await page.locator("#stage canvas").boundingBox();
  await page.mouse.move(b.x + 250, b.y + 300);
  await page.mouse.down();
  await page.mouse.move(b.x + 560, b.y + 280, { steps: 40 });
  await page.mouse.up();
  await wait(page, 500);
  await page.click('[data-view="three"]');
  await wait(page, 900);
  await page.click("#explode");
  await wait(page, 1800);
  for (const id of ["battery", "motors", "cargo"]) { await page.click(`#parts button[data-id="${id}"]`); await wait(page, 1700); }
  await page.click("#reset");
  await wait(page, 1800);
});

writeFileSync(`${out}/checks.json`, JSON.stringify({ results, measure, errors }, null, 2));
for (const r of results) console.log(r.ok ? "PASS" : "FAIL", r.name, r.detail);
console.log(JSON.stringify(measure));
console.log(errors.join("\n") || "no console errors or warnings");
await browser.close();
