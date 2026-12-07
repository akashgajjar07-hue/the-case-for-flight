import { badge, load, num, segmented, $ } from "./dom.ts";
import { indexRows, lookup, type Selection } from "./decide.ts";
import { format } from "./format.ts";
import { ARCH, ENVELOPE, INPUT_LABEL, STATION, VERDICT_ICON, VERDICT_WORD, onSelection, select, selection } from "./state.ts";

export const cfg = (path: string, value: number, fmt: Parameters<typeof format>[1]) =>
  `<span data-claim="config:assumptions.yml#/${path}|${fmt}">${format(value, fmt)}</span>`;

export function controls(site: any) {
  const a = site.assumptions;
  return {
    eligible: site.eligible_per_day.map((v: number, i: number) => ({ value: String(i), html: cfg(`eligible_per_day/values/${i}`, v, "int") })),
    urgent: a.urgent_share.map((v: number, i: number) => ({ value: String(i), html: cfg(`inputs/urgent_share/values/${i}`, v, "pct0") })),
    road: ["Low", "Middle", "High"].map((w, i) => ({ value: String(i), html: w })),
    opex: a.fixed_opex.map((v: number, i: number) => ({ value: String(i), html: cfg(`inputs/fixed_opex/values/${i}`, v, "aedk") })),
  };
}

export async function initInvest(site: any) {
  const [decide, exposure] = await Promise.all([load("decide.json"), load("exposure.json")]);
  const index = indexRows(decide.rows);
  const col = Object.fromEntries(decide.columns.map((c: string, i: number) => [c, i])) as Record<string, number>;
  const root = $("#invest-tool");
  root.innerHTML = `<div class="panel" id="invest-controls">
      <div id="c-arch"></div><div id="c-ed"></div><div id="c-urgent"></div><div id="c-road"></div><p class="note" id="road-note"></p><div id="c-opex"></div>
      <h3>Stress it</h3><div id="c-ground"></div><div id="c-env"></div>
      <p class="note">Grounding choices are stress scenarios informed by the dated suspension timeline further down, not measured durations for any operator.</p>
      <p class="pin" aria-hidden="true" id="i-pin"></p>
    </div>
    <div class="panel verdict" aria-live="polite" id="verdict-card"></div>`;
  const opts = controls(site);
  const ctl = (id: string, legend: string, options: { value: string; html: string }[], key: keyof Selection, numeric = true) =>
    segmented($(id), legend, options, String(selection[key]), (v) => select({ [key]: numeric ? Number(v) : v } as Partial<Selection>));
  ctl("#c-arch", "Your network", Object.entries(ARCH).map(([value, html]) => ({ value, html })), "archetype", false);
  ctl("#c-ed", "Light parcels per day that could fly", opts.eligible, "ed");
  ctl("#c-urgent", "Share of them that are urgent", opts.urgent, "urgent");
  ctl("#c-road", "What your road operation costs", opts.road, "road");
  ctl("#c-opex", "Yearly fixed cost of running drones", opts.opex, "opex");
  ctl("#c-ground", "Days grounded in the first year", decide.grounding.map((d: number, i: number) => ({ value: String(d), html: cfg(`grounding/days/${i}`, d, "int") })), "grounding");
  ctl("#c-env", "Weather the aircraft can take", Object.entries(ENVELOPE).map(([value, html]) => ({ value, html })), "envelope", false);

  function render() {
    const i = lookup(index, selection);
    const row = decide.rows[i];
    const verdict: string = row[col.verdict];
    const [invest, gain, none] = [row[col.invest], row[col.no_gain], row[col.no_feasible]];
    const total = decide.per_cell;
    const n = (c: number | string, key: string, value: number, fmt: any, ...rest: number[]) => num("decide.json", ["rows", i, col[key], ...rest], value, fmt);
    const count = (key: string, value: number) => n("", key, value, "int");
    const of = num("decide.json", ["per_cell"], total, "int");
    const explain: Record<string, string> = {
      ROAD_WINS: `No tested fleet gains money against road, in any of the ${of} tested combinations of the inputs you did not choose.`,
      INFEASIBLE_SERVICE: selection.ed === 0
        ? "With no eligible parcels there is no drone service to run."
        : `Demand is more than the tested fleets can carry within the utilisation limit, in all ${of} tested combinations.`,
      INSUFFICIENT_EVIDENCE: "The answer flips inside the tested ranges. Do not commit capital until the inputs below are known.",
      CONDITIONALLY_POSITIVE: `A drone fleet gains money in every one of the ${of} tested combinations. It is still conditional on authorisation, which is unknown.`,
    };
    const flips: any[] = row[col.flips];
    const bars: number[] = row[col.base_dnpv_n0124];
    const util: number[] = row[col.base_util_n0124];
    const max = Math.max(1, ...bars.map(Math.abs));
    const lo = Math.min(0, ...bars), hi = Math.max(0, ...bars), span = hi - lo || 1;
    const zero = (-lo / span) * 100;
    const decision = row[col.base_decision], baseN = row[col.base_n];
    const station = STATION[selection.archetype];
    const pass = exposure.stations[station][selection.envelope].pass_share;
    const eStar = row[col.base_e_star];
    $("#road-note").innerHTML = `${["Low", "Middle", "High"][selection.road]}: driver and vehicle at ${cfg(`inputs/c_time/values/${selection.road}`, site.assumptions.c_time[selection.road], "aed")} an hour, plus ${cfg(`inputs/c_km/values/${selection.road}`, site.assumptions.c_km[selection.road], "d1")} dirhams per km.`;
    $("#i-pin").innerHTML = `<span class="v-${verdict}">${VERDICT_ICON[verdict]} ${VERDICT_WORD[verdict]}</span>`;
    $("#verdict-card").innerHTML = `
      <div class="panel-head">${badge("analytic")}<span class="note">${ARCH[selection.archetype]}</span></div>
      <p class="verdict-word v-${verdict}" data-verdict="${verdict}"><span class="verdict-icon" aria-hidden="true">${VERDICT_ICON[verdict]}</span>${VERDICT_WORD[verdict]}</p>
      <p>${explain[verdict]}</p>
      <div class="mix" role="img" aria-label="Share of tested combinations where investing wins, where road is as good or better, and where no fleet can serve">
        <i class="m-invest" style="width:${(100 * invest) / total}%"></i><i class="m-gain" style="width:${(100 * gain) / total}%"></i><i class="m-none" style="width:${(100 * none) / total}%"></i></div>
      <ul class="legend"><li><span class="swatch" style="background:var(--teal)"></span>Invest: ${count("invest", invest)}</li>
        <li><span class="swatch" style="background:var(--ink)"></span>Road is as good or better: ${count("no_gain", gain)}</li>
        <li><span class="swatch" style="background:repeating-linear-gradient(45deg,var(--slate) 0 3px,#fff 3px 6px)"></span>No fleet can serve: ${count("no_feasible", none)}</li></ul>
      ${flips.length && verdict === "INSUFFICIENT_EVIDENCE" ? `<p class="takeaway-line">Flips on its own: ${flips.map((f) => INPUT_LABEL[f.input].toLowerCase()).join(", ")}.</p>` : ""}
      <h3>Value over the years, with everything else at its middle value</h3>
      <div class="bars">${bars.map((v, k) => `<div class="bar-row"><span>${k === 0 ? "No drones" : `<span data-noclaim="id">${decide.capacities[k]}</span> drone${k > 1 ? "s" : ""}`}</span>
          <span class="bar-track" aria-hidden="true"><span class="bar-zero" style="left:${zero}%"></span><span class="bar-fill ${v < 0 ? "neg" : ""}" style="left:${v < 0 ? zero - (-v / span) * 100 : zero}%;width:${Math.max((Math.abs(v) / span) * 100, v ? 0.6 : 0)}%"></span></span>
          <span class="value">${num("decide.json", ["rows", i, col.base_dnpv_n0124, k], v, "aedk")}</span></div>`).join("")}</div>
      <p class="note">Net present value against road only${max > 1 ? "" : ""}. Busiest fleet use: ${n("", "base_util_n0124", util[1], "pct0", 1)} for one drone.</p>
      <p class="takeaway-line">${decision === 0 ? `At those middle values: buy <span data-noclaim="id">${baseN}</span> drone${baseN > 1 ? "s" : ""}.` : decision === 1 ? "At those middle values: buy no drones. Stay on road." : "At those middle values: no tested fleet can serve this demand, so buy none."}</p>
      <p class="note">${eStar === null ? "No tested fleet reaches break-even at those values." : `Break-even needs about ${n("", "base_e_star", eStar, "int")} urgent parcels a year.`}</p>
      <ul class="chips">
        <li><b>Economics</b>${VERDICT_WORD[verdict]}</li>
        <li><b>Weather exposure (proxy)</b>Open ${num("exposure.json", ["stations", station, selection.envelope, "pass_share"], pass, "pct0")} of operating hours</li>
        <li><b>Regulatory</b>Unknown</li>
        <li><b>Safety</b>Not assessed</li>
      </ul>`;
  }
  onSelection(render);
  render();
  return { decide, exposure, index, col };
}
