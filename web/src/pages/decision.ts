// Decision Lab: every answer is a lookup of computed combinations. Nothing here invents a number.
import { initShell, prov, ready } from "../site/shell.ts";
import { facility, roadPath } from "../site/lineart.ts";
import { $, $$, load, num, segmented } from "../dom.ts";
import { indexRows, lookup, simulatedAllowed, type Selection } from "../decide.ts";
import { format } from "../format.ts";
import "./decision.css";

const WORD: Record<string, string> = { ROAD_WINS: "Keep vans", INSUFFICIENT_EVIDENCE: "It depends", CONDITIONALLY_POSITIVE: "Drones pay back", INFEASIBLE_SERVICE: "Over fleet capacity", NO_PARCELS: "No parcels" };
const ICON: Record<string, string> = { ROAD_WINS: "✕", INSUFFICIENT_EVIDENCE: "?", CONDITIONALLY_POSITIVE: "✓", INFEASIBLE_SERVICE: "⊘", NO_PARCELS: "–" };
const PLAN: Record<string, string> = { P1: "Drone first", P2: "Lowest expected cost while on time", P3: "Drone only for urgent parcels" };
const NET: Record<string, string> = { compact_urban: "Compact city", dispersed_industrial: "Spread-out industrial" };
const LIMITS: Record<string, string> = { conservative: "Cautious", permissive: "Tolerant" };
const ROAD = ["Low", "Middle", "High"];
/** The six inputs that vary inside one answer, three settings each (3 to the power 6 scenarios). */
const VARIED = "cost per flight, how often a flight turns back, handling cost per parcel, aircraft and hub price, cost of capital and years of operation";
const INPUT: Record<string, string> = { eligible_per_day: "parcels a day", urgent_share: "urgent share", road_rate: "road cost", fixed_opex: "yearly fixed cost", capex: "aircraft and hub price", c_d: "cost per flight", p_fb: "how often a flight turns back", discount: "cost of capital", horizon: "years of operation", h: "handling cost" };

function miniNet(kind: string) {
  const pts = kind === "compact_urban" ? [[22, 30], [38, 22], [54, 30], [30, 44], [48, 44]] : [[10, 46], [34, 14], [70, 40], [86, 16], [56, 52]];
  const hub = kind === "compact_urban" ? [38, 36] : [46, 32];
  return `<svg class="la mini" viewBox="0 0 96 60" aria-hidden="true">${pts.map(([x, y]) => `<path class="road" stroke-width="1.2" d="${roadPath(hub[0], hub[1], x, y, 0.5)}"/>`).join("")}${pts.map(([x, y]) => facility(x, y + 6, 0.42)).join("")}<rect x="${hub[0] - 5}" y="${hub[1] - 5}" width="10" height="10" rx="2" fill="#1756D1"/></svg>`;
}

async function main() {
  initShell();
  const [decide, des, site, gate1] = await Promise.all([load("decide.json"), load("des.json"), load("site.json"), load("atmos/gate1.json")]);
  const index = indexRows(decide.rows);
  const col = Object.fromEntries(decide.columns.map((c: string, i: number) => [c, i])) as Record<string, number>;
  const executed: number[] = des.design.executed_capacities;
  const N = decide.per_cell;
  const s: Selection & { view: string } = { archetype: "dispersed_industrial", envelope: "conservative", grounding: 0, ed: 3, urgent: 1, road: 1, opex: 1, view: "after_fixed_aed" };
  const a = site.assumptions;
  const cfg = (path: (string | number)[], v: number, f: Parameters<typeof format>[1]) => num("site.json", path, v, f, true);
  /** The model files zero demand under "no feasible service"; on screen it is its own neutral state. */
  const state = (row: any[]): string => (site.eligible_per_day[row[col.i_ed]] === 0 ? "NO_PARCELS" : row[col.verdict]);

  /* ---------- controls ---------- */
  $("#controls").innerHTML = `<div id="c-net"></div><div id="c-ed"></div><div id="c-urgent"></div><div id="c-road"></div><p class="note road-note" id="road-note"></p>
    <details class="advanced" id="advanced"><summary>Advanced</summary><div id="c-opex"></div><div id="c-env"></div>
    <p class="note">Each answer covers ${num("decide.json", ["per_cell"], N, "int", true)} scenarios: <span data-noclaim="id">3 settings for each of 6 inputs (3⁶)</span>. The inputs are ${VARIED}.</p></details>
    <fieldset class="stress"><legend>No-fly stress test</legend><p class="note">A separate what-if: days the drones cannot fly in the first year. Stress scenarios, not forecasts.</p><div id="c-ground"></div></fieldset>`;
  const ctl = (id: string, legend: string, options: { value: string; html: string }[], key: keyof Selection, numeric = true) =>
    segmented($(id), legend, options, String(s[key]), (v) => { (s as any)[key] = numeric ? Number(v) : v; render(); });
  ctl("#c-net", "Your network", Object.keys(NET).map((k) => ({ value: k, html: `${miniNet(k)}<span>${NET[k]}</span>` })), "archetype", false);
  ctl("#c-ed", "Parcels a day that could fly", site.eligible_per_day.map((v: number, i: number) => ({ value: String(i), html: cfg(["eligible_per_day", i], v, "int") })), "ed");
  ctl("#c-urgent", "Share that are urgent", a.urgent_share.map((v: number, i: number) => ({ value: String(i), html: cfg(["assumptions", "urgent_share", i], v, "pct0") })), "urgent");
  ctl("#c-road", "Your road cost level", ROAD.map((w, i) => ({ value: String(i), html: w })), "road");
  ctl("#c-opex", "Yearly fixed cost of running drones", a.fixed_opex.map((v: number, i: number) => ({ value: String(i), html: cfg(["assumptions", "fixed_opex", i], v, "aedk") })), "opex");
  ctl("#c-env", "Weather limits", Object.keys(LIMITS).map((k) => ({ value: k, html: LIMITS[k] })), "envelope", false);
  ctl("#c-ground", "Days grounded", decide.grounding.map((d: number, i: number) => ({ value: String(d), html: num("decide.json", ["grounding", i], d, "int", true) })), "grounding");
  $("#controls").querySelector("#c-net")!.classList.add("net-choice");

  /* ---------- result ---------- */
  const rowFor = (patch: Partial<Selection> = {}) => { const i = lookup(index, { ...s, ...patch }); return { i, row: decide.rows[i] }; };
  const n = (i: number, key: string, v: any, f: Parameters<typeof format>[1], ...rest: number[]) => num("decide.json", ["rows", i, col[key], ...rest], v, f, true);

  function verdict() {
    const { i, row } = rowFor();
    const v: string = state(row);
    const [inv, gain, none] = [row[col.invest], row[col.no_gain], row[col.no_feasible]];
    const of = num("decide.json", ["per_cell"], N, "int", true);
    const headline: Record<string, string> = {
      ROAD_WINS: "Keep vans. Drones don't pay back here.",
      INSUFFICIENT_EVIDENCE: `It depends: ${n(i, "invest", inv, "int")} of ${of} scenarios favour buying drones.`,
      CONDITIONALLY_POSITIVE: "Drones pay back here, if they are allowed to fly.",
      INFEASIBLE_SERVICE: "Too many parcels for the fleets we tested.",
      NO_PARCELS: "No parcels to deliver: no verdict.",
    };
    const why: Record<string, string> = {
      ROAD_WINS: `No drone fleet beat vans and couriers in any of the ${of} scenarios. Road already carries these parcels cheaply.`,
      INSUFFICIENT_EVIDENCE: `Buying a drone fleet paid back in ${n(i, "invest", inv, "int")} scenarios. In the rest, road was as good or better, or no tested fleet could carry the load. The answer turns on prices you can't see here.`,
      CONDITIONALLY_POSITIVE: `A drone fleet beat road in every one of the ${of} scenarios.`,
      INFEASIBLE_SERVICE: `In all ${of} scenarios, every tested fleet of one, two or four drones would be busy more than <span data-noclaim="id">85%</span> of its flyable time.`,
      NO_PARCELS: "With no parcels that could fly, there is nothing to compare.",
    };
    const next: Record<string, string> = {
      ROAD_WINS: "Stay with road. Measure your urgent volume and courier spend before looking again.",
      INSUFFICIENT_EVIDENCE: "Don't commit money yet. Get real quotes for aircraft, flights and fixed costs first.",
      CONDITIONALLY_POSITIVE: "Price a small pilot. Confirm permission to operate first, because it is unknown today.",
      INFEASIBLE_SERVICE: "Plan for more aircraft than we tested, or share the work with road.",
      NO_PARCELS: "Find out how many of your parcels are light enough to fly.",
    };
    // what would change it: the nearest tested volume or road cost with a different answer
    const changes: string[] = [];
    site.eligible_per_day.forEach((d: number, k: number) => { const to = state(rowFor({ ed: k }).row); if (k !== s.ed && to !== v && changes.length < 2 && Math.abs(k - s.ed) === 1) changes.push(`At ${cfg(["eligible_per_day", k], d, "int")} parcels a day the answer becomes “${WORD[to].toLowerCase()}”.`); });
    ROAD.forEach((w, k) => { const to = state(rowFor({ road: k }).row); if (k !== s.road && to !== v && changes.length < 3) changes.push(`With ${w.toLowerCase()} road costs it becomes “${WORD[to].toLowerCase()}”.`); });
    const flips: any[] = row[col.flips];
    const change = changes.length ? changes.join(" ") : flips.length ? `Inside this answer, ${flips.map((f) => INPUT[f.input] ?? f.input).join(", ")} can flip it on their own.` : "No nearby choice changes this answer.";
    $("#verdict").innerHTML = `<div class="row verdict-meta">${prov("calculation")}<span class="note">${NET[s.archetype]} · ${LIMITS[s.envelope]} weather limits · ${of} scenarios · fixed cost ${cfg(["assumptions", "fixed_opex", s.opex], a.fixed_opex[s.opex], "aedk")} a year</span></div>
      <p class="verdict-line v-${v}" data-verdict="${v}"><span class="v-icon" aria-hidden="true">${ICON[v]}</span><span class="v-text">${headline[v]}</span></p>
      ${v === "NO_PARCELS" ? `<div class="mix"><i class="m-void" style="width:100%"></i></div>
      <ul class="legend"><li><span class="swatch" style="background:var(--line)"></span>No parcels in any scenario, so nothing to compare</li></ul>` : `<div class="mix" role="img" aria-label="Of the scenarios: buying drones pays back, road as good or better, every fleet over capacity">
        <i class="m-invest" style="width:${(100 * inv) / N}%"></i><i class="m-gain" style="width:${(100 * gain) / N}%"></i><i class="m-none" style="width:${(100 * none) / N}%"></i></div>
      <ul class="legend"><li><span class="swatch" style="background:var(--cobalt)"></span>Buying drones pays back: ${n(i, "invest", inv, "int")}</li><li><span class="swatch" style="background:var(--petrol)"></span>Road as good or better: ${n(i, "no_gain", gain, "int")}</li><li><span class="swatch hatch"></span>Every fleet over capacity: ${n(i, "no_feasible", none, "int")}</li></ul>
      <p class="note">Counts out of ${of} scenarios. They are not chances.</p>`}
      <p class="note scen">${of} scenarios = <span data-noclaim="id">3 settings for each of 6 inputs (3⁶)</span>: ${VARIED}.</p>
      <div class="three-part"><div><h3>Why</h3><p>${why[v]}</p></div><div><h3>What would change this</h3><p>${change}</p></div><div><h3>What a planner would do next</h3><p>${next[v]}</p></div></div>`;
    $("#road-note").innerHTML = `${ROAD[s.road]}: driver and vehicle at ${cfg(["assumptions", "c_time", s.road], a.c_time[s.road], "aed")} an hour, plus ${cfg(["assumptions", "c_km", s.road], a.c_km[s.road], "d1")} dirhams a km.`;
    return { v, i, row, headline: headline[v], why: why[v], change, next: next[v] };
  }

  /* ---------- Chart A: fleet plans from the simulation ---------- */
  function chartA() {
    const demand = site.eligible_per_day[s.ed];
    const set = des.cells.map((c: any, k: number) => ({ ...c, k })).filter((c: any) => c.archetype === s.archetype && c.demand === demand && c.weather === "observed"
      && c.envelope === s.envelope && c.grounding === s.grounding && simulatedAllowed(c.n, executed));
    if (!set.length) {
      $("#chart-a").innerHTML = `<p class="unavailable">Not simulated for these choices. The simulation ran ${des.design.demand_levels.map((d: number, k: number) => num("des.json", ["design", "demand_levels", k], d, "int", true)).join(", ")} parcels a day, with cautious limits, tolerant limits, or cautious limits and a ${num("decide.json", ["grounding", 2], decide.grounding[2], "int", true)}-day no-fly scenario. Pick one of those to see the fleet plans.</p>`;
      return null;
    }
    const order = ["P3", "P2", "P1"];
    set.sort((x: any, y: any) => order.indexOf(x.policy) - order.indexOf(y.policy) || x.n - y.n);
    const view = s.view;
    const vals = set.map((c: any) => c[view]);
    const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals), span = hi - lo || 1;
    const zero = (-lo / span) * 100;
    const pp = set.flatMap((c: any) => c.d_urgent_pp_ci);
    const plo = Math.min(0, ...pp), phi = Math.max(0, ...pp), pspan = phi - plo || 1;
    const px = (v: number) => ((v - plo) / pspan) * 100;
    const b = des.baseline.findIndex((x: any) => x.archetype === s.archetype && x.demand === demand);
    const money = (c: any) => {
      const v = c[view], shown = num("des.json", ["cells", c.k, view], v, "aedkabs", true);
      return v >= 0 ? `<span class="gain">saves ${shown} a year</span>` : `<span class="loss">▲ costs ${shown} more</span>`;
    };
    // the exported interval is for running savings; the ownership view shifts it by the same fixed cost as the value
    const shift = (c: any) => c.saving_aed - c[view];
    const rows = set.map((c: any) => {
      const v = c[view], left = v < 0 ? zero - (-v / span) * 100 : zero, width = (Math.abs(v) / span) * 100;
      const [cl, ch] = c.d_urgent_pp_ci;
      return `<div class="fa-row" role="row" data-n="${c.n}" data-policy="${c.policy}">
        <span class="fa-name" role="rowheader">${PLAN[c.policy]} · <span data-noclaim="id">${c.n}</span> drone${c.n > 1 ? "s" : ""}</span>
        <span class="fa-track" role="cell"><i class="fa-zero" style="left:${zero}%"></i><i class="fa-bar ${v < 0 ? "neg" : "pos"}" data-value="${v}" style="left:${left}%;width:${width}%"></i><i class="fa-range" style="left:${zero + ((c.saving_ci[0] - shift(c)) / span) * 100}%;width:${((c.saving_ci[1] - c.saving_ci[0]) / span) * 100}%"></i></span>
        <span class="fa-money" role="cell">${money(c)}</span>
        <span class="fa-dots" role="cell"><i class="fa-zero" style="left:${px(0)}%"></i><i class="fa-ci" style="left:${px(cl)}%;width:${px(ch) - px(cl)}%"></i><i class="fa-dot ${c.service_feasible ? "" : "late"}" style="left:${px(c.d_urgent_pp)}%"></i></span>
        <span class="fa-pp" role="cell">${num("des.json", ["cells", c.k, "d_urgent_pp"], c.d_urgent_pp, "d1abs", true)} pts ${c.d_urgent_pp < 0 ? "lower" : "higher"}${c.service_feasible ? "" : ` <span class="warn-text" title="${c.d_urgent_pp_ci[0] < -1 ? "Urgent on-time share may be more than one point lower than vans only" : "More parcels left undelivered than vans only"}">✕ ${c.d_urgent_pp_ci[0] < -1 ? "fails on time" : "more undelivered"}</span>`}</span></div>`;
    }).join("");
    const best = [...set].filter((c: any) => c.service_feasible).sort((x: any, y: any) => y[view] - x[view])[0];
    const answer = !best ? "No drone plan passes the service test here."
      : best[view] > 0 ? `Best plan that passes the service test: ${PLAN[best.policy].toLowerCase()} with <span data-noclaim="id">${best.n}</span> drone${best.n > 1 ? "s" : ""}, which ${money(best)}.`
        : `Every drone plan costs more than vans only. The closest is ${PLAN[best.policy].toLowerCase()} with <span data-noclaim="id">${best.n}</span> drone${best.n > 1 ? "s" : ""}: it ${money(best)}.`;
    $("#chart-a").innerHTML = `<div class="row fa-head">${prov("simulation")}<label class="check"><input type="checkbox" id="fa-running" ${view === "saving_aed" ? "checked" : ""}> Running costs only <span class="note">(not a measure of profit)</span></label></div>
      <p class="answer" id="fa-answer">${answer}</p>
      <div class="fa" role="table" aria-label="Yearly cost and on-time change for each fleet plan, compared with vans and couriers only">
        <div class="fa-row fa-cols" role="row"><span role="columnheader">Plan</span><span role="columnheader">Yearly cost vs vans only</span><span role="columnheader"><span class="sr-only">Amount</span></span><span role="columnheader">Urgent parcels on time, vs vans only</span><span role="columnheader"><span class="sr-only">Points</span></span></div>
        <div class="fa-row pinned" role="row"><span class="fa-name" role="rowheader">Vans and couriers only</span><span class="fa-track" role="cell"><i class="fa-zero" style="left:${zero}%"></i></span><span class="fa-money" role="cell">the comparison</span>
          <span class="fa-dots" role="cell"><i class="fa-zero" style="left:${px(0)}%"></i><i class="fa-dot road" style="left:${px(0)}%"></i></span><span class="fa-pp" role="cell">${num("des.json", ["baseline", b, "on_time_urgent"], des.baseline[b].on_time_urgent, "pct1", true)} on time</span></div>
        ${rows}</div>
      <ul class="legend"><li><span class="swatch" style="background:var(--cobalt)"></span>Saves money</li><li><span class="swatch" style="background:var(--warning)"></span>Costs more</li><li><span class="swatch dot"></span>Change in the share of urgent parcels on time, with its 95% range</li><li><span class="swatch range"></span>Thin line on a bar: 95% range of the cost</li></ul>
      <div class="three-part"><div><h3>What this shows</h3><p>Each drone plan next to vans and couriers alone, for one simulated year, averaged over many runs.</p></div>
        <div><h3>Why it matters</h3><p>${view === "after_fixed_aed" ? "Owning drones costs money every year, even when flights save a little." : "Running costs leave out the price of owning the drones."}</p></div>
        <div><h3>What a planner would do</h3><p>Only consider plans that save money and pass the service test.</p></div></div>
      <p class="note">Service test: the urgent on-time share is no more than <span data-noclaim="id">1</span> point below vans only, allowing for uncertainty. No more parcels may go undelivered than with vans only.</p>
      <p class="note">Simulation with a ${cfg(["assumptions", "urgent_share", 1], a.urgent_share[1], "pct0")} urgent share and middle road costs. Full ownership uses the middle fixed cost and aircraft price, ${num("site.json", ["assumptions", "fixed_opex", 1], a.fixed_opex[1], "aedk", true)} a year plus the purchase spread over the planned years.</p>`;
    $<HTMLInputElement>("#fa-running").addEventListener("change", (e) => { s.view = (e.target as HTMLInputElement).checked ? "saving_aed" : "after_fixed_aed"; chartA(); $("#fa-running").focus(); memo(); });
    return { best, answer };
  }

  /* ---------- Chart B: the verdict matrix ---------- */
  function chartB() {
    const cells = site.eligible_per_day.map((d: number, k: number) => `<tr><th scope="row">${cfg(["eligible_per_day", k], d, "int")}</th>${ROAD.map((_, r) => {
      const { i, row } = rowFor({ ed: k, road: r });
      const v = state(row), on = k === s.ed && r === s.road;
      return `<td><button type="button" class="cell v-${v}" data-ed="${k}" data-road="${r}" aria-pressed="${on}"><span class="cell-word"><span aria-hidden="true">${ICON[v]}</span> ${WORD[v]}</span><span class="cell-k">${v === "NO_PARCELS" ? "no verdict" : v === "INFEASIBLE_SERVICE" ? "fleets too busy" : `${n(i, "invest", row[col.invest], "int")} of ${num("decide.json", ["per_cell"], N, "int", true)} pay back`}</span></button></td>`;
    }).join("")}</tr>`).join("");
    $("#chart-b").innerHTML = `<div class="row">${prov("calculation")}</div><div class="scroll-x"><table class="matrix"><caption class="sr-only">Verdict by parcels a day and road cost</caption>
      <thead><tr><th scope="col">Parcels a day</th>${ROAD.map((w) => `<th scope="col">${w} road cost</th>`).join("")}</tr></thead><tbody>${cells}</tbody></table></div>
      <p class="note">Counts are scenarios in which buying drones pays back, not chances. “Over fleet capacity” means every tested fleet would be busy more than <span data-noclaim="id">85%</span> of its flyable time.</p>`;
    $$<HTMLButtonElement>("#chart-b .cell").forEach((btn) => btn.addEventListener("click", () => {
      s.ed = Number(btn.dataset.ed); s.road = Number(btn.dataset.road);
      $<HTMLInputElement>(`#c-ed input[value="${s.ed}"]`).checked = true; $<HTMLInputElement>(`#c-road input[value="${s.road}"]`).checked = true;
      render(); $<HTMLButtonElement>(`#chart-b .cell[data-ed="${s.ed}"][data-road="${s.road}"]`).focus();
    }));
  }

  /* ---------- Chart C: break-even strip ---------- */
  function chartC() {
    const { i, row } = rowFor();
    const steps = site.eligible_per_day.map((d: number, k: number) => {
      const r = rowFor({ ed: k }).row, dec = r[col.base_decision], bn = r[col.base_n];
      const word = d === 0 ? "No parcels" : dec === 0 ? `Buy <span data-noclaim="id">${bn}</span>` : dec === 1 ? "Don't buy" : "Over capacity";
      return `<li class="step d${d === 0 ? "-void" : dec} ${k === s.ed ? "here" : ""}"><span class="step-x">${cfg(["eligible_per_day", k], d, "int")}</span><span class="step-bar"></span><span class="step-word">${word}</span></li>`;
    }).join("");
    const e = row[col.base_e_star];
    $("#chart-c").innerHTML = `<div class="row">${prov("calculation")}</div><ol class="steps" aria-label="Decision at each tested parcel volume">${steps}</ol>
      <p class="answer">${e === null ? "Not reached in the tested range for these choices." : `Break-even needs about ${n(i, "base_e_star", e, "int")} urgent parcels a year.`}</p>`;
  }

  /* ---------- memo ---------- */
  let last: ReturnType<typeof verdict>;
  function memo() {
    const today = new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
    const fa = document.getElementById("fa-answer")?.innerHTML;
    $("#memo").innerHTML = `<header><p class="eyebrow">Decision memo</p><p class="memo-date">${today}</p></header>
      <h3>${last.headline}</h3>
      <dl><dt>Inputs</dt><dd>${NET[s.archetype]} network. ${$("#c-ed input:checked + span").innerHTML} parcels a day could fly, ${$("#c-urgent input:checked + span").innerHTML} urgent. ${ROAD[s.road]} road costs. Fixed cost ${$("#c-opex input:checked + span").innerHTML} a year. ${LIMITS[s.envelope]} weather limits. ${$("#c-ground input:checked + span").innerHTML} no-fly days.</dd>
      <dt>Why</dt><dd>${last.why}</dd>${fa ? `<dt>Fleet plans</dt><dd>${fa}</dd>` : ""}
      <dt>Conditions</dt><dd>${last.change} Permission to operate is unknown. Safety was not assessed.</dd>
      <dt>Not tested</dt><dd>Aircraft range, payload and battery life. Weekdays-only demand. Real market prices.</dd>
      <dt>Next evidence to get</dt><dd>${last.next}</dd></dl>
      <p class="note">Source: The Case for Flight, ${prov("calculation")} and ${prov("simulation")} results. Costs are stated assumptions.</p>`;
  }

  function lanes() {
    const li = document.getElementById("lanes-li");
    if (s.archetype !== "dispersed_industrial") { li?.remove(); return; }
    if (li) return;
    const L = gate1.industrial_lanes, g = (k: string, j: number) => num("atmos/gate1.json", ["industrial_lanes", k, j], L[k][j], "d1", true);
    $("#disclosures").insertAdjacentHTML("beforeend", `<li id="lanes-li"><b>Distances in the industrial network.</b> The drone lanes ran ${g("flown_road_km", 0)} to ${g("flown_road_km", 2)} km by road (${g("flown_straight_km", 0)} to ${g("flown_straight_km", 2)} km in a straight line), one way. Drone range, battery and payload were not modelled.</li>`);
  }

  function render() {
    last = verdict();
    chartA(); chartB(); chartC(); memo(); lanes();
    document.documentElement.dataset.verdict = last.v;
  }

  $("#memo-copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("#memo").innerText); $("#memo-status").textContent = "Memo copied."; }
    catch { $("#memo-status").textContent = "Copy was blocked. Select the memo text instead."; }
  });
  $("#memo-print").addEventListener("click", () => { document.body.classList.add("print-memo"); print(); document.body.classList.remove("print-memo"); });
  render();
  ready();
  (window as any).__lab = { s, render, rowFor, col };
}
main();
