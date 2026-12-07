import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { format } from "../../src/format.ts";
import { open, WIDTHS } from "./helpers.ts";

for (const width of WIDTHS) {
  test(`both pages render without errors or sideways scroll at ${width}px`, async ({ page }) => {
    const errors = await open(page, "", width);
    for (const id of ["takeaways", "hero-scene", "parcel-game", "invest-tool", "changes-tool", "sky-tool", "fleet-tool", "replay-tool", "evidence-list"])
      await expect(page.locator(`#${id}`)).not.toBeEmpty();
    await expect(page.locator("[role=alert]")).toHaveCount(0);
    await expect(page.locator("#r-map")).toBeAttached();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    errors.push(...(await open(page, "method/", width)));
    await expect(page.locator("#method-body table").first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    expect(errors).toEqual([]);
  });
}

for (const [route, width] of [["", 1280], ["", 360], ["method/", 1280], ["method/", 360]] as const) {
  test(`no serious accessibility violations on /${route} at ${width}px`, async ({ page, browserName }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page, route, width);
    const axe = new AxeBuilder({ page });
    // headless Firefox crashes while axe measures contrast on the long page; Chromium and WebKit measure it
    if (browserName === "firefox" && route === "") axe.disableRules(["color-contrast"]);
    const result = await axe.analyze();
    const bad = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical")
      .map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.target.join(" ")} ${n.failureSummary}`).join(" | ")}`);
    expect(bad).toEqual([]);
  });
}

test("every research number on screen equals its file and key", async ({ page }) => {
  await open(page);
  const claims = await page.$$eval('[data-claim^="result:"]', (els) => els.map((e) => [e.getAttribute("data-claim")!, e.textContent!.trim()]));
  expect(claims.length).toBeGreaterThan(40);
  const files: Record<string, any> = {};
  for (const [claim, shown] of claims) {
    const [ref, fmt] = claim.slice("result:".length).split("|");
    const [file, pointer] = ref.split("#/");
    files[file] ??= await (await page.request.get(`./data/${file}`)).json();
    const value = pointer.split("/").reduce((node, key) => node[key], files[file]);
    expect(shown, claim).toBe(format(value, fmt as any));
  }
});

test("no simulated element refers to a fleet size that was not run", async ({ page }) => {
  await open(page);
  const executed: number[] = (await (await page.request.get("./data/des.json")).json()).design.executed_capacities;
  const seen = new Set<number>();
  for (const arch of ["compact_urban", "dispersed_industrial"]) {
    await page.locator(`#f-arch input[value=${arch}]`).check({ force: true });
    for (const demand of ["30", "60", "120"]) {
      await page.locator(`#f-demand input[value="${demand}"]`).check({ force: true });
      for (const n of await page.$$eval("[data-sim-n]", (els) => els.map((e) => Number((e as HTMLElement).dataset.simN ?? e.getAttribute("data-sim-n"))))) seen.add(n);
    }
  }
  expect(seen.size).toBeGreaterThan(0);
  for (const n of seen) expect(executed).toContain(n);
});

test("parcel game: pulling a box off a running van saves little, flying urgent parcels saves trips", async ({ page }) => {
  await open(page);
  const saving = page.locator("#p-receipt .saving");
  const box = page.locator('.parcel[data-kind="van"][data-i="0"]');
  await box.focus();
  await page.keyboard.press("Enter");
  await expect(saving).toHaveText("−AED 21");
  await page.locator("#p-reset").click();
  await page.locator("#p-only").click();
  await expect(saving).toHaveText("AED 74");
});

test("decision selector: each choice gives a verdict, including a grounded and an empty case", async ({ page }) => {
  await open(page);
  const verdict = page.locator("#verdict-card [data-verdict]");
  for (const name of ["c-arch", "c-ed", "c-urgent", "c-road", "c-opex", "c-ground", "c-env"]) {
    const inputs = page.locator(`#${name} input`);
    for (let i = 0; i < (await inputs.count()); i++) {
      await inputs.nth(i).check({ force: true });
      await expect(verdict).toHaveText(/Road wins|Infeasible service|Insufficient evidence|Conditionally positive/);
    }
  }
  await page.locator('#c-ed input[value="0"]').check({ force: true });
  await expect(verdict).toContainText("Infeasible service");
});

test("evidence drawer opens from a number and closes", async ({ page }) => {
  await open(page);
  await page.locator("#verdict-card button.ev").first().click();
  await expect(page.locator("#evidence-drawer")).toBeVisible();
  await expect(page.locator("#evidence-drawer code")).toContainText("data/decide.json");
  await page.keyboard.press("Escape");
  await expect(page.locator("#evidence-drawer")).toBeHidden();
});

test("weather shuffle, replay and guided tour respond", async ({ page }) => {
  await open(page);
  await page.locator("#s-shuffle").click();
  await expect(page.locator("#s-shuffle-state")).toContainText("shuffled");
  const clock = page.locator("#r-clock");
  await page.locator("#r-time").fill("720");
  await expect(clock).toHaveText("12:00");
  await page.locator("#r-play").click();
  await expect(clock).not.toHaveText("12:00");
  await page.locator("#r-play").click();
  await page.locator("#r-list button").nth(3).click();
  await expect(page.locator("#r-story")).toContainText("Parcel 4");
  await page.locator("#tour-start").click();
  for (let i = 0; i < 7; i++) await page.locator('.tour [data-go="next"]').click();
  await expect(page.locator(".tour")).toHaveCount(0);
});

test("touch targets are at least 44px on a phone", async ({ page }) => {
  await open(page, "", 360);
  const small = await page.$$eval(".button, .seg-row label, .top nav a, summary, .parcel, .month, .parcel-list button, .check, input[type=range]", (els) =>
    els.filter((e) => e.getClientRects().length && !e.closest(".sr-only"))
      .map((e) => [e.outerHTML.slice(0, 80), e.getBoundingClientRect().height] as const)
      .filter(([, h]) => h < 43.5));
  expect(small).toEqual([]);
});
