import "./styles.css";
import { initChanges } from "./changes.ts";
import { initChecklist } from "./checklist.ts";
import { $, load, num } from "./dom.ts";
import { initEvidence } from "./evidence.ts";
import { initFleet } from "./fleet.ts";
import { initHero } from "./hero.ts";
import { initInvest } from "./invest.ts";
import { initParcel } from "./parcel.ts";
import { initReplay } from "./replay.ts";
import { initSky } from "./sky.ts";
import { initTour } from "./tour.ts";
import { VERDICT_WORD } from "./state.ts";

/** Three findings, written around whatever the files say. */
async function takeaways() {
  const [des, exposure] = await Promise.all([load("des.json"), load("exposure.json")]);
  const find = (arch: string) => des.verdicts.findIndex((v: any) => v.archetype === arch && v.envelope === "conservative" && v.grounding_days === 0);
  const wins = (k: number) => `${num("des.json", ["verdicts", k, "invest"], des.verdicts[k].invest, "int")} of ${num("des.json", ["verdicts", k, "combinations"], des.verdicts[k].combinations, "int")}`;
  const head = (k: number, place: string) => `${place}: ${VERDICT_WORD[des.verdicts[k].verdict].toLowerCase()}`;
  const u = find("compact_urban"), d = find("dispersed_industrial");
  const sky = exposure.stations.OMAL.conservative;
  const items: [string, string, string, string][] = [
    [head(u, "Short urban hops"), `In the simulation, investing won in ${wins(u)} tested combinations. Vans and couriers already make these trips cheaply.`, "#fleet", "See the fleet comparison"],
    [head(d, "Spread-out industrial sites"), `Investing won in ${wins(d)} tested combinations. A case may exist, but only under particular costs and volumes, so find those out before buying.`, "#changes", "What to find out"],
    ["The weather shuts the door in blocks", `Under cautious limits, Al Ain airport weather passed ${num("exposure.json", ["stations", "OMAL", "conservative", "pass_share"], sky.pass_share, "pct0")} of daytime hours, and a closure lasted ${num("exposure.json", ["stations", "OMAL", "conservative", "runs_observed", "mean_run_h"], sky.runs_observed.mean_run_h, "d1")} hours on average.`, "#sky", "When the sky closes"],
  ];
  const buyNone = des.verdicts.every((v: any) => v.base_case.decision !== "INVEST");
  $("#bottom-line").innerHTML = `<p class="bottom-line"><span>Bottom line</span>${buyNone ? "With every input at its middle value, buy no drones. Stay on road, and measure your urgent parcel volume and road costs before revisiting." : "The answer depends on your network. Read the findings below before spending."}</p>`;
  $("#takeaways").innerHTML = items.map(([title, body, href, link]) => `<li><h3>${title}</h3><div><p>${body}</p><a href="${href}">${link} →</a></div></li>`).join("");
}

function failed(sel: string, error: unknown) {
  console.error(error);
  $(sel).innerHTML = `<p class="panel" role="alert">This figure could not load. Reload the page, or read the findings in the code repository.</p>`;
}

async function main() {
  initEvidence();
  initHero();
  initParcel();
  initTour();
  await takeaways().catch((e) => failed("#takeaways", e));
  try {
    const site = await load("site.json");
    const ctx = await initInvest(site);
    await initChanges(site, ctx);
    await initSky(site);
  } catch (e) { failed("#invest-tool", e); }
  await initFleet().catch((e) => failed("#fleet-tool", e));
  const method = await load("method.json");
  // the replay is published only when the simulation passed its independent recomputation
  if (method.recompute?.all_match && method.tests.failed === 0) await initReplay().catch((e) => failed("#replay-tool", e));
  else $("#replay-tool").innerHTML = `<p class="panel">The replay is omitted because the simulation checks did not all pass.</p>`;
  await initChecklist().catch((e) => failed("#evidence-list", e));
  document.documentElement.dataset.ready = "true";
  if (location.hash) document.querySelector(location.hash)?.scrollIntoView();
}
main();
