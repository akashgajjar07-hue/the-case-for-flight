/** Dumps rendered text with its provenance so the Python claims checker can verify every number. */
import { test, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { open } from "./helpers.ts";

type Entry = { text: string; claim: string | null; noclaim: string | null };

const dump = (page: Page): Promise<Entry[]> => page.evaluate(() => {
  const out: { text: string; claim: string | null; noclaim: string | null }[] = [];
  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      if (node.textContent!.trim()) out.push({ text: node.textContent!, claim: null, noclaim: null });
      return;
    }
    if (!(node instanceof Element) || ["SCRIPT", "STYLE", "NOSCRIPT"].includes(node.tagName)) return;
    const claim = node.getAttribute("data-claim");
    if (claim) return void out.push({ text: node.textContent!, claim, noclaim: null });
    const noclaim = node.getAttribute("data-noclaim") ?? (["PRE", "CODE"].includes(node.tagName) ? "code" : null);
    if (noclaim) return void out.push({ text: node.textContent!, claim: null, noclaim });
    for (const attr of ["aria-label", "title", "alt"]) {
      const v = node.getAttribute(attr);
      if (v && !node.classList.contains("ev")) out.push({ text: v, claim: null, noclaim: node.closest("[data-noclaim]")?.getAttribute("data-noclaim") ?? null });
    }
    node.childNodes.forEach(walk);
  };
  walk(document.body);
  return out;
});

test("dump rendered text for the claims checker", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "text is the same in every browser");
  const pages: Record<string, Entry[]> = {};
  await open(page);
  pages.home = await dump(page);
  for (const arch of ["compact_urban", "dispersed_industrial"]) {
    for (const sel of [`#c-arch input[value=${arch}]`, `#f-arch input[value=${arch}]`]) await page.locator(sel).check({ force: true });
    await page.locator("#f-view input[value=after_fixed_aed]").check({ force: true });
    pages[`after-${arch}`] = await dump(page);
    await page.locator("#f-view input[value=saving_aed]").check({ force: true });
    await page.locator("#f-overlay").check();
    pages[`overlay-${arch}`] = await dump(page);
  }
  for (const station of ["OMAA", "OMAL"]) {
    await page.locator(`#s-station input[value=${station}]`).check({ force: true });
    await page.locator("#s-env input[value=permissive]").check({ force: true });
    pages[`sky-${station}`] = await dump(page);
  }
  for (const policy of ["P0", "P1", "P2", "P3"]) {
    await page.locator(`#r-policy input[value=${policy}]`).check({ force: true });
    const buttons = page.locator("#r-list button");
    for (let i = 0; i < (await buttons.count()); i += 9) await buttons.nth(i).click();
    pages[`replay-${policy}`] = await dump(page);
  }
  await page.locator("#p-all").click();
  await page.locator("#verdict-card button.ev").first().click();
  pages.drawer = await dump(page);
  await open(page, "method/");
  pages.method = await dump(page);
  mkdirSync("../results/tmp", { recursive: true });
  writeFileSync("../results/tmp/dom.json", JSON.stringify(pages));
});
