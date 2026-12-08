/** Dumps rendered text with its provenance so the Python claims checker can verify every number (G2). */
import { test, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { open, scrollThrough } from "./helpers.ts";

type Entry = { text: string; claim: string | null; noclaim: string | null };

const dump = (page: Page): Promise<Entry[]> => page.evaluate(() => {
  const out: { text: string; claim: string | null; noclaim: string | null }[] = [];
  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      if (node.textContent!.trim()) out.push({ text: node.textContent!, claim: null, noclaim: null });
      return;
    }
    if (!(node instanceof Element) || ["SCRIPT", "STYLE", "NOSCRIPT"].includes(node.tagName)) return;
    if (node.closest("[hidden]") && node.tagName !== "BODY") return;
    const claim = node.getAttribute("data-claim");
    if (claim) return void out.push({ text: node.textContent!, claim, noclaim: null });
    const noclaim = node.getAttribute("data-noclaim") ?? (["PRE", "CODE"].includes(node.tagName) ? "code" : null);
    if (noclaim) return void out.push({ text: node.textContent!, claim: null, noclaim });
    for (const attr of ["aria-label", "title", "alt"]) {
      const v = node.getAttribute(attr);
      if (v) out.push({ text: v, claim: null, noclaim: node.closest("[data-noclaim]")?.getAttribute("data-noclaim") ?? null });
    }
    node.childNodes.forEach(walk);
  };
  walk(document.body);
  return out;
});

test("dump rendered text for the claims checker", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "text is the same in every browser");
  test.setTimeout(300_000);
  const pages: Record<string, Entry[]> = {};
  for (const route of ["", "summary/", "drone/", "evidence/", "method/"]) {
    await open(page, route === "method/" ? "evidence/" : route);
    await scrollThrough(page);
    pages[route || "home"] = await dump(page);
  }
  // home: both parcel cases revealed
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page);
  await page.locator('[data-guess="road"]').click();
  pages["home-van"] = await dump(page);
  await page.locator("#tab-courier").click();
  await page.locator('[data-guess="drone"]').click();
  pages["home-courier"] = await dump(page);
  // drone: every part panel and every stepper step
  await open(page, "drone/");
  for (const id of ["shell", "battery", "electronics", "sensors", "frame", "motors", "rotors", "cargo", "landing"]) {
    await page.locator(`#parts button[data-id="${id}"]`).click();
    pages[`drone-${id}`] = await dump(page);
  }
  for (let i = 0; i < 6; i++) { await page.evaluate((i) => (window as any).__stepper.show(i), i); pages[`stepper-${i}`] = await dump(page); }
  // decision lab: a spread of combinations, both cost views
  await open(page, "decision/");
  let k = 0;
  for (const archetype of ["compact_urban", "dispersed_industrial"]) for (const envelope of ["conservative", "permissive"]) for (const grounding of [0, 30, 122, 186])
    for (const ed of [0, 1, 2, 3, 4, 5]) for (const road of [0, 2]) {
      for (const view of ["after_fixed_aed", "saving_aed"]) {
        await page.evaluate((s) => { const lab = (window as any).__lab; Object.assign(lab.s, s); lab.render(); }, { archetype, envelope, grounding, ed, road, urgent: (ed + road) % 3, opex: (ed + grounding) % 3, view });
        if (view === "saving_aed" && ![2, 3, 4].includes(ed)) continue;
        pages[`lab-${k++}`] = await dump(page);
      }
    }
  // weather: both stations and limits in the year view, every no-fly choice
  await open(page, "weather/");
  await page.locator("#weave-band").scrollIntoViewIfNeeded();
  await page.waitForSelector("html[data-weave=ready]");
  for (const st of ["OMAA", "OMAL"]) for (const env of ["conservative", "permissive"]) {
    await page.locator(`#wv-station input[value=${st}]`).check({ force: true });
    await page.locator(`#wv-env input[value=${env}]`).check({ force: true });
    pages[`weave-${st}-${env}`] = await dump(page);
  }
  for (let d = 0; d < 4; d++) for (let o = 0; o < 3; o++) {
    await page.locator(`#nf-days input[value="${d}"]`).check({ force: true });
    await page.locator(`#nf-opex input[value="${o}"]`).check({ force: true });
    pages[`nofly-${d}-${o}`] = await dump(page);
  }
  // network: every plan at a few times, with parcels selected
  await open(page, "network/");
  for (const p of ["P0", "P1", "P2", "P3"]) {
    await page.evaluate(() => scrollTo(0, 0)); // the plan buttons sit above the sticky playback bar
    await page.locator(`#b-policy input[value=${p}]`).check({ force: true });
    for (const t of ["480", "720", "1260"]) {
      await page.locator("#b-time").fill(t);
      await page.locator("#b-tokens button").nth(Number(t) % 60).click();
      pages[`board-${p}-${t}`] = await dump(page);
    }
  }
  mkdirSync("../results/tmp", { recursive: true });
  writeFileSync("../results/tmp/dom.json", JSON.stringify(pages));
});
