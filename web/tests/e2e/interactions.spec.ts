// G3 and G4: interactions with pointer, touch and keyboard, and charts that agree with their controls and data.
import { expect, test } from "@playwright/test";
import { open } from "./helpers.ts";

test.describe("parcel ledger", () => {
  const panel = (c: string) => `[data-case-panel="${c}"]`;
  test("ordinary route is the default: 2 against 18 plus 5 = 23, so AED 21 more", async ({ page }) => {
    await open(page);
    const van = page.locator(panel("van"));
    await expect(van).toBeVisible();
    await expect(page.locator(panel("courier"))).toBeHidden();
    await expect(van.locator(".plan-total b")).toHaveText(["AED 2", "AED 23"]);
    await expect(van.locator(".plan").nth(1)).toContainText("AED 18");
    await expect(van.locator(".plan").nth(1)).toContainText("One flight in 12 needs a backup trip (AED 60)");
    await expect(van.locator(".pt-result")).toContainText("costs AED 21 more");
    await expect(van.locator(".dots12 i")).toHaveCount(12);
    await expect(van.locator(".dots12 i.on")).toHaveCount(1);
    await expect(van.getByRole("img", { name: /one flight in twelve/ })).toBeVisible();
    await expect(page.locator("[data-guess]")).toHaveCount(0);
  });
  test("dedicated courier by keyboard: 60 against 23, so AED 37 saved", async ({ page }) => {
    await open(page);
    await page.locator('.pt-tabs [data-case="courier"]').focus();
    await page.keyboard.press("Enter");
    const c = page.locator(panel("courier"));
    await expect(c.locator(".plan-total b")).toHaveText(["AED 60", "AED 23"]);
    await expect(c.locator(".avoided s")).toHaveText("AED 60");
    await expect(c.locator(".pt-result")).toContainText("save AED 37");
    await expect(page.locator(panel("van"))).toBeHidden();
  });
  test("rapid toggling settles on the last choice, and reduced motion shows the end state at once", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page);
    await page.locator("#pt-stage").scrollIntoViewIfNeeded();
    for (let i = 0; i < 7; i++) await page.locator(`.pt-tabs [data-case="${i % 2 ? "van" : "courier"}"]`).click();
    await expect(page.locator(".pt")).toHaveAttribute("data-case", "courier");
    await expect(page.locator("html")).toHaveAttribute("data-revealed", "courier", { timeout: 1500 });
    await expect(page.locator("[data-case-panel]:visible")).toHaveCount(1);
  });
  test("phone: road plan stacks above the drone plan, and the case survives a change of shape", async ({ page }) => {
    await open(page);
    await page.locator('.pt-tabs [data-case="courier"]').click();
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator("#pt-stage svg")).toHaveAttribute("data-layout", "tall");
    const [road, drone] = await page.locator(`${panel("courier")} .plan`).evaluateAll((els) => els.map((e) => e.getBoundingClientRect().toJSON()));
    expect(drone.top).toBeGreaterThanOrEqual(road.bottom);
    await expect(page.locator(".pt")).toHaveAttribute("data-case", "courier");
  });
  test("without JavaScript both cases and the three findings are readable", async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto("");
    await expect(page.locator(panel("van"))).toBeVisible();
    await expect(page.locator(panel("courier"))).toBeVisible();
    await expect(page.locator(".finding h3")).toHaveCount(3);
    for (const el of await page.locator(".finding").all()) await expect(el).toHaveCSS("opacity", "1");
    await context.close();
  });
});

test.describe("drone viewer", () => {
  test("activate, rotate, zoom, select all nine parts from two angles, explode five times without drift, presets, Esc", async ({ page }) => {
    test.setTimeout(240_000);
    await open(page, "drone/");
    const v = () => page.evaluate(() => { const a = (window as any).__atmos; return { ...a.camera(), amount: a.amount() }; });
    // page scroll is normal before activation
    await page.mouse.move(400, 500);
    await page.mouse.wheel(0, 300);
    await page.waitForTimeout(200);
    expect(await page.evaluate(() => scrollY)).toBeGreaterThan(0);
    await page.evaluate(() => scrollTo(0, 0));
    await page.locator("#activate").click();
    await expect(page.locator("html")).toHaveAttribute("data-viewer", "ready", { timeout: 30000 });
    await page.mouse.click(5, 5); // stops the turntable
    const start = await page.evaluate(() => [...(window as any).__atmos.groups.values()].flatMap((g: any) => g.position.toArray()));
    // wait for each animation to finish (not a fixed sleep), so a slow machine cannot read a half-way frame
    const settled = (to: number) => page.waitForFunction((to) => (window as any).__atmos.amount() === to, to);
    for (let i = 0; i < 5; i++) { await page.locator("#explode").click(); await settled(1); await page.locator("#assemble").click(); await settled(0); }
    const end = await page.evaluate(() => [...(window as any).__atmos.groups.values()].flatMap((g: any) => g.position.toArray()));
    expect(Math.max(...start.map((x: number, i: number) => Math.abs(x - end[i])))).toBeLessThan(1e-6);
    // drag to rotate
    const box = (await page.locator("#stage canvas").boundingBox())!;
    const before = await v();
    await page.mouse.move(box.x + 200, box.y + 200); await page.mouse.down(); await page.mouse.move(box.x + 420, box.y + 220, { steps: 8 }); await page.mouse.up();
    expect(Math.abs((await v()).azimuth - before.azimuth)).toBeGreaterThan(5);
    // zoom: buttons, keyboard and Ctrl + wheel
    const z0 = (await v()).zoom;
    await page.locator("#zoom-in").click();
    expect((await v()).zoom).toBeLessThan(z0);
    await page.locator("#stage canvas").dispatchEvent("wheel", { deltaY: 300, ctrlKey: true, bubbles: true, cancelable: true });
    await page.locator("#stage canvas").focus();
    await page.keyboard.press("ArrowLeft");
    // presets glide to their angles
    await page.locator('[data-view="front"]').click();
    await page.waitForFunction(() => (window as any).__atmos.camera().azimuth === 0); // the glide has finished
    expect(Math.abs((await v()).azimuth)).toBeLessThan(0.5);
    // select every part by clicking it, from the front and from the three-quarter view, taken apart
    await page.locator("#explode").click(); await settled(1);
    for (const view of ["front", "three"]) {
      await page.locator(`[data-view="${view}"]`).click();
      await page.waitForFunction((to) => (window as any).__atmos.camera().azimuth === to, view === "front" ? 0 : -32);
      for (const id of ["shell", "battery", "electronics", "sensors", "frame", "motors", "rotors", "cargo", "landing"]) {
        // deselect (waiting for an absent button would hang), then click a point that really lies on the part
        const pressed = page.locator('#parts button[aria-pressed="true"]');
        if (await pressed.count()) await pressed.click();
        await expect(pressed).toHaveCount(0);
        const p = await page.evaluate((id) => (window as any).__atmos.hitPoint(id), id);
        expect(p, `${id} visible from ${view}`).not.toBeNull();
        const b = (await page.locator("#stage canvas").boundingBox())!;
        await page.mouse.click(b.x + p.x, b.y + p.y);
        const at = await page.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return `${e?.tagName}.${e?.className}`; }, [b.x + p.x, b.y + p.y]);
        await expect(page.locator(`#parts button[data-id="${id}"]`), `${id} from ${view}, element at point ${at}, y=${Math.round(b.y + p.y)}`).toHaveAttribute("aria-pressed", "true");
        await expect(page.locator("#detail h3")).not.toHaveText("Pick a part");
      }
    }
    await page.keyboard.press("Escape");
    await expect(page.locator("#activate")).toBeVisible();
    await page.locator("#reset").click(); await settled(0);
    expect((await v()).amount).toBe(0);
  });
  test("pinch zooms on a touch screen", async ({ browser, browserName }) => {
    test.skip(browserName !== "chromium", "touch is emulated through Chromium's protocol");
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
    const page = await ctx.newPage();
    await page.goto("./drone/");
    await page.waitForSelector("html[data-ready]");
    await page.locator("#activate").tap();
    await page.waitForSelector("html[data-viewer=ready]", { timeout: 30000 });
    const cdp = await ctx.newCDPSession(page);
    const b = (await page.locator("#stage canvas").boundingBox())!;
    const cx = b.x + b.width / 2, cy = b.y + b.height / 2, z0 = await page.evaluate(() => (window as any).__atmos.camera().zoom);
    const pts = (d: number) => [{ x: cx - d, y: cy, id: 1 }, { x: cx + d, y: cy, id: 2 }];
    await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: pts(30) });
    for (let d = 40; d <= 110; d += 10) await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: pts(d) });
    await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await page.waitForTimeout(300);
    expect(await page.evaluate(() => (window as any).__atmos.camera().zoom)).toBeLessThan(z0);
    // the whole aircraft fits at phone width
    const fits = await page.evaluate(() => { const a = (window as any).__atmos; const host = document.getElementById("stage")!; return [...a.groups.keys()].every((id: string) => { const p = a.screenOf(id); return p.x > 0 && p.x < host.clientWidth && p.y > 0 && p.y < host.clientHeight; }); });
    expect(fits).toBe(true);
    await ctx.close();
  });
});

test("service stepper: next, back, dots and the end", async ({ page }) => {
  await open(page, "drone/");
  for (let i = 0; i < 5; i++) await page.locator("#svc-next").click();
  await expect(page.locator("#svc-copy h3")).toContainText("The backup van");
  await expect(page.locator(".svc.s5.on")).toHaveCount(2);
  await page.locator("#svc-back").click();
  await expect(page.locator("#svc-copy h3")).toContainText("Permission: Unknown");
  await page.locator('#svc-dots button[data-step="0"]').click();
  await expect(page.locator("#svc-back")).toBeDisabled();
});

test("decision lab: every computed combination gives a consistent verdict, chart, matrix and memo", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "the sweep is data logic; it runs once");
  test.setTimeout(600_000);
  await open(page, "decision/");
  const problems = await page.evaluate(async () => {
    const lab = (window as any).__lab;
    const WORD: Record<string, RegExp> = { ROAD_WINS: /Keep vans/, INSUFFICIENT_EVIDENCE: /It depends/, CONDITIONALLY_POSITIVE: /Drones pay back/, INFEASIBLE_SERVICE: /Too many parcels/, NO_PARCELS: /no verdict/ };
    const out: string[] = [];
    let n = 0;
    for (const archetype of ["compact_urban", "dispersed_industrial"]) for (const envelope of ["conservative", "permissive"]) for (const grounding of [0, 30, 122, 186])
      for (let ed = 0; ed < 6; ed++) for (let urgent = 0; urgent < 3; urgent++) for (let road = 0; road < 3; road++) for (let opex = 0; opex < 3; opex++) {
        Object.assign(lab.s, { archetype, envelope, grounding, ed, urgent, road, opex, view: "after_fixed_aed" });
        lab.render();
        n++;
        const { row } = lab.rowFor();
        const v = ed === 0 ? "NO_PARCELS" : row[lab.col.verdict];
        const line = document.querySelector(".verdict-line")!;
        if (line.getAttribute("data-verdict") !== v || !WORD[v].test(line.textContent!)) out.push(`verdict ${archetype} ${envelope} ${grounding} ${ed}${urgent}${road}${opex}`);
        const cell = document.querySelector('#chart-b .cell[aria-pressed="true"]') as HTMLElement;
        if (!cell || Number(cell.dataset.ed) !== ed || Number(cell.dataset.road) !== road || !cell.classList.contains(`v-${v}`)) out.push(`matrix ${n}`);
        if (!document.querySelector("#memo h3")!.textContent!.trim() || document.querySelector("#memo h3")!.textContent !== line.textContent!.replace(/^[✕?✓⊘–]/, "")) out.push(`memo ${n}`);
        // bars: width over track equals |value| over the span, within a pixel
        const bars = [...document.querySelectorAll<HTMLElement>(".fa-bar")];
        if (bars.length) {
          const vals = bars.map((b) => Number(b.dataset.value));
          const span = Math.max(0, ...vals) - Math.min(0, ...vals) || 1;
          for (const b of bars) {
            const track = b.parentElement!.getBoundingClientRect().width;
            const want = (Math.abs(Number(b.dataset.value)) / span) * track;
            if (Math.abs(b.getBoundingClientRect().width - want) > 1.01) out.push(`bar ${n} ${b.getBoundingClientRect().width} vs ${want}`);
            if ((Number(b.dataset.value) < 0) !== b.classList.contains("neg")) out.push(`sign ${n}`);
          }
        }
      }
    return { n, out: out.slice(0, 20) };
  });
  expect(problems.n).toBe(2592);
  expect(problems.out).toEqual([]);
});

test("decision lab: scenario count, neutral zero demand, capacity wording and punctuality direction", async ({ page }) => {
  await open(page, "decision/");
  const decide = await page.evaluate(async () => (await fetch("/the-case-for-flight/data/decide.json")).json());
  expect(["c_d", "p_fb", "h", "capex", "discount", "horizon"].reduce((n, k) => n * decide.axes[k].length, 1)).toBe(decide.per_cell);
  await expect(page.locator("#verdict .scen")).toContainText("729 scenarios = 3 settings for each of 6 inputs (3⁶)");
  await page.locator('#c-ed input[value="0"]').check({ force: true });
  await expect(page.locator(".verdict-line")).toHaveText(/No parcels to deliver: no verdict/);
  await expect(page.locator(".verdict-line")).toHaveAttribute("data-verdict", "NO_PARCELS");
  await expect(page.locator('#chart-b .cell[data-ed="0"]').first()).toContainText("no verdict");
  await expect(page.locator("#verdict")).not.toContainText("Can't be served");
  await page.locator('#c-ed input[value="5"]').check({ force: true });
  await expect(page.locator("#verdict")).toContainText("busy more than 85% of its flyable time");
  await page.locator('#c-ed input[value="3"]').check({ force: true });
  const rows = await page.locator(".fa-row[data-n] .fa-pp").allInnerTexts();
  expect(rows.length).toBeGreaterThan(0);
  for (const text of rows) expect(text).toMatch(/^[0-9.]+ pts (higher|lower)/);
  await expect(page.locator("#chart-a")).not.toContainText("less punctual");
});

test("decision lab: the verdict sentence reads as one block of text", async ({ page }) => {
  await open(page, "decision/");
  await page.locator('#c-ed input[value="4"]').check({ force: true });
  const line = page.locator(".verdict-line");
  await expect(line).toContainText("It depends");
  // the sentence must be a single flowing element beside the icon, not split into columns
  expect(await line.evaluate((el) => el.children.length)).toBe(2);
});

test("decision lab: fleet sizes are only those simulated, labels never overlap, rapid toggling settles", async ({ page }) => {
  for (const width of [390, 1440]) {
    await open(page, "decision/", width);
    const executed: number[] = (await (await page.request.get("./data/des.json")).json()).design.executed_capacities;
    for (const ed of ["2", "3", "4"]) {
      await page.locator(`#c-ed input[value="${ed}"]`).check({ force: true });
      const ns = await page.$$eval(".fa-row[data-n]", (els) => els.map((e) => Number((e as HTMLElement).dataset.n)));
      expect(ns.length).toBeGreaterThan(0);
      for (const n of ns) expect(executed).toContain(n);
      const overlaps = await page.$$eval(".fa-row", (rows) => rows.flatMap((r) => {
        const kids = [...r.querySelectorAll(".fa-name, .fa-money, .fa-pp")].map((k) => k.getBoundingClientRect());
        const hits: string[] = [];
        for (let i = 0; i < kids.length; i++) for (let j = i + 1; j < kids.length; j++) {
          const a = kids[i], b = kids[j];
          if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) hits.push(r.textContent!.slice(0, 40));
        }
        return hits;
      }));
      expect(overlaps, `width ${width}`).toEqual([]);
      const clipped = await page.$$eval(".fa-name, .fa-money, .fa-pp", (els) => els.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent!.slice(0, 40)));
      expect(clipped, `width ${width}`).toEqual([]);
    }
    const box = page.locator("#fa-running");
    for (let i = 0; i < 9; i++) await page.locator("#fa-running").click();
    await page.waitForTimeout(500);
    expect(await box.isChecked()).toBe(true);
    const running = await page.$$eval(".fa-bar", (b) => b.map((x) => Number((x as HTMLElement).dataset.value)));
    const cells = await page.evaluate(() => { const lab = (window as any).__lab; return lab.s.view; });
    expect(cells).toBe("saving_aed");
    expect(running.length).toBeGreaterThan(0);
  }
});

test("weather: conditions, year view and no-fly buttons respond", async ({ page }) => {
  await open(page, "weather/");
  for (const c of ["heat", "wind", "dust", "clear"]) {
    await page.locator(`#conds input[value=${c}]`).check({ force: true });
    await expect(page.locator("#sky-frame")).toHaveAttribute("data-cond", c);
  }
  await page.locator("#record summary").click();
  await expect(page.locator("html")).toHaveAttribute("data-weave", "ready", { timeout: 15000 });
  const pixels = () => page.evaluate(() => (document.getElementById("wv-rec") as HTMLCanvasElement).toDataURL().length);
  const a = await pixels();
  await page.locator('#wv-station input[value="OMAL"]').check({ force: true });
  await page.locator('#wv-year input[value="2019"]').check({ force: true });
  expect(await pixels()).not.toBe(a);
  await page.locator('#wv-months button[data-m="0"]').click();
  await expect(page.locator("#wv-table tbody tr")).toHaveCount(31);
  for (const [i, days] of [[0, 0], [1, 30], [2, 122], [3, 186]] as const) {
    await page.locator(`#nf-days input[value="${i}"]`).check({ force: true });
    const box = () => page.evaluate(() => { const f = document.getElementById("nf-fill")!, w = document.getElementById("nf-strip")!.clientWidth; return [f.getBoundingClientRect().width / w, f.offsetLeft / w]; });
    await expect.poll(async () => Math.abs((await box())[0] - days / 365), { timeout: 8000 }).toBeLessThan(0.01);
    expect(Math.abs((await box())[1] - 59 / 365)).toBeLessThan(0.01);
    await expect(page.locator("#nf-count")).toContainText(`Shaded: ${days} of 365 days`);
  }
  await page.locator('#nf-opex input[value="0"]').check({ force: true });
  await expect(page.locator("#nf-meter")).toContainText("AED");
});

test("weather heatmap: Abu Dhabi by default, month totals, marked extremes, controls", async ({ page }) => {
  await open(page, "weather/");
  await expect(page.locator('#mh-station input[value="OMAA"]')).toBeChecked();
  await expect(page.locator('#mh-env input[value="conservative"]')).toBeChecked();
  await expect(page.locator("#mh-scope")).toContainText("Abu Dhabi airport, 2019 to 2025, 08:00 to 20:00");
  await expect(page.locator("table.mh tbody tr")).toHaveCount(12);
  await expect(page.locator("table.mh td.low")).toHaveCount(1);
  await expect(page.locator("table.mh td.high")).toHaveCount(1);
  await expect(page.locator("table.mh .mh-total small")).toHaveCount(2);
  await expect(page.locator("#mh-answer")).toContainText("August was the weakest month, with 50%");
  for (let i = 0; i < 6; i++) await page.locator(`#mh-station input[value="${i % 2 ? "OMAA" : "OMAL"}"]`).check({ force: true });
  await page.locator('#mh-station input[value="OMAL"]').check({ force: true });
  await expect(page.locator("#mh-answer")).toContainText("June was the weakest month, with 30%");
});

test("same bad weather: equal counts, longest runs 4 and 1, bars to scale, 36 cases", async ({ page }) => {
  await open(page, "weather/");
  const rows = await page.locator(".idea-strip").evaluateAll((els) => els.map((el) => [...el.children].map((c) => (c.classList.contains("bad") ? 1 : 0))));
  expect(rows.map((r) => r.length)).toEqual([12, 12]);
  expect(rows.map((r) => r.reduce<number>((a, b) => a + b, 0))).toEqual([4, 4]);
  expect(rows.map((r) => Math.max(...r.join("").split("0").map((x) => x.length)))).toEqual([4, 1]);
  await expect(page.locator(".idea-sum b")).toHaveText(["4 h", "1 h"]);
  const widths = () => page.locator(".sp-track").evaluateAll((els) => els.map((el) => el.firstElementChild!.getBoundingClientRect().width / el.getBoundingClientRect().width));
  for (const [station, values] of [["OMAA", [4.628, 1.721]], ["OMAL", [5.854, 2.444]]] as const) {
    await page.locator(`#sp-station input[value="${station}"]`).check({ force: true });
    await expect(page.locator(".sp-value")).toHaveText(values.map((v) => `${v.toFixed(1)} h`));
    (await widths()).forEach((w, i) => expect(Math.abs(w - values[i] / 6)).toBeLessThan(0.01));
  }
  await expect(page.locator(".cases i")).toHaveCount(36);
  await expect(page.locator(".cases i.fewer")).toHaveCount(30);
  await expect(page.locator(".cases i.more")).toHaveCount(0);
  await expect(page.locator(".cases i.unclear")).toHaveCount(6);
  await expect(page.locator("#record")).not.toHaveAttribute("open", "");
  await expect(page.locator("#record details")).toHaveCount(0);
});

test("dispatch board: play, pause, seek, rewind, speed and selection", async ({ page }) => {
  await open(page, "network/");
  const t = async () => Number(await page.locator("html").getAttribute("data-board-time"));
  await page.locator('.speeds button:has-text("16")').click();
  const t0 = await t();
  await page.locator("#b-play").click();
  await page.waitForTimeout(1200);
  await page.locator("#b-play").click();
  const t1 = await t();
  expect(t1).toBeGreaterThan(t0);
  await page.waitForTimeout(400);
  expect(await t()).toBe(t1);
  await page.locator("#b-time").fill("780");
  await expect(page.locator("#b-clock")).toHaveText("13:00");
  await page.locator("#b-fwd").click();
  await expect(page.locator("#b-clock")).toHaveText("13:15");
  await page.locator("#b-rewind").click();
  await expect(page.locator("#b-clock")).toHaveText("07:00");
  await page.locator("#b-tokens button").nth(5).click();
  await expect(page.locator("#b-card h3")).toContainText("Parcel");
  await expect(page.locator(".g-bar:visible")).toHaveCount(0); // nothing has happened at the start of the day
  await page.locator("#b-time").fill("780");
  await page.locator(".g-bar:visible").first().click();
  await expect(page.locator("#b-card")).toContainText("So far");
  for (const p of ["P0", "P1", "P3"]) {
    await page.evaluate(() => scrollTo(0, 0)); // the plan buttons sit above the sticky playback bar
    await page.locator(`#b-policy input[value=${p}]`).check({ force: true });
    await expect(page.locator(".compare-card tr.here th")).toBeVisible();
  }
});

test("network: nothing later than the clock is shown, at three replay times", async ({ page }) => {
  await open(page, "network/");
  for (const at of [8 * 60 + 30, 13 * 60, 18 * 60]) {
    await page.locator("#b-time").fill(String(at));
    const found = await page.evaluate((at) => {
      const board = (window as any).__board, day = board.day(), problems: string[] = [];
      for (const b of document.querySelectorAll<HTMLElement>("#b-gantt .g-bar")) {
        if (b.hidden !== Number(b.dataset.start) > at) problems.push(`bar ${b.dataset.start}`);
        if (!b.hidden) {
          const track = b.parentElement!.getBoundingClientRect(), box = b.getBoundingClientRect();
          const clockX = track.left + ((at - 420) / 840) * track.width;
          if (box.right > clockX + 6) problems.push(`bar runs past the clock ${b.dataset.start}`);
        }
      }
      const done = day.parcels.filter((p: any) => p.delivered !== null && p.delivered <= at);
      const [ontime, late, failed] = [...document.querySelectorAll("#b-totals dd")].map((d) => Number(d.textContent));
      if (ontime + late !== done.length || failed !== 0) problems.push(`totals ${ontime} ${late} ${failed} against ${done.length}`);
      return problems;
    }, at);
    expect(found, `at ${at}`).toEqual([]);
    for (const text of await page.locator("#b-card .events li span").allInnerTexts()) {
      const [h, m] = text.split(":").map(Number);
      if (text) expect(h * 60 + m).toBeLessThanOrEqual(at);
    }
  }
});

test("network: whole-day stacked bars match the exported events for every plan", async ({ page }) => {
  await open(page, "network/");
  const replay = await page.evaluate(async () => (await fetch("/the-case-for-flight/data/replay.json")).json());
  const expected: Record<string, number[]> = { P0: [59, 1, 0], P1: [52, 8, 0], P2: [47, 10, 3], P3: [59, 1, 0] };
  for (const [k, [ontime, late, failed]] of Object.entries(expected)) {
    const ps = replay.policies[k].parcels;
    expect([ps.filter((p: any) => p.delivered !== null && p.delivered <= p.deadline).length, ps.filter((p: any) => p.delivered === null).length]).toEqual([ontime, failed]);
    const row = page.locator(`.day-bars li[data-policy="${k}"]`);
    await expect(row.locator(".db-text")).toHaveText(`${ontime} on time · ${late} late · ${failed} undelivered, of 60`);
    const widths = await row.locator(".db-track").evaluate((el) => [...el.children].map((c) => c.getBoundingClientRect().width / el.getBoundingClientRect().width));
    [ontime, late, failed].filter(Boolean).forEach((n, i) => expect(Math.abs(widths[i] - n / 60)).toBeLessThan(0.005));
  }
  await expect(page.locator("#b-undelivered")).toContainText("3 parcels were booked between 17:40 and 17:48");
  await expect(page.locator("#b-undelivered")).toContainText("don't isolate a single cause");
  for (const k of ["P0", "P1", "P2", "P3"]) {
    await page.locator(`#b-policy input[value="${k}"]`).check({ force: true });
    await expect(page.locator("#b-rule")).not.toBeEmpty();
  }
});
