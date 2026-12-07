import { scaleLinear } from "d3-scale";
import { extent } from "d3-array";
import { $, badge, load, num, segmented } from "./dom.ts";
import { simulatedAllowed } from "./decide.ts";
import { format } from "./format.ts";
import { ARCH, ENVELOPE, VERDICT_ICON, VERDICT_WORD } from "./state.ts";

export const POLICY: Record<string, string> = { P1: "Drone first", P2: "Cheapest on time", P3: "Drone for urgent only" };

const marker = (policy: string, x: number, y: number, filled: boolean) => {
  const style = `fill="${filled ? "#7450e8" : "#fff"}" stroke="${filled ? "#29204d" : "#7450e8"}" stroke-width="2"`;
  if (policy === "P1") return `<circle cx="${x}" cy="${y}" r="7" ${style}/>`;
  if (policy === "P2") return `<rect x="${x - 6.5}" y="${y - 6.5}" width="13" height="13" rx="2" ${style}/>`;
  return `<path d="M${x} ${y - 8}L${x + 8} ${y + 6}H${x - 8}Z" ${style}/>`;
};

export async function initFleet() {
  const des = await load("des.json");
  const executed: number[] = des.design.executed_capacities;
  const state = { archetype: "dispersed_industrial", demand: 60, view: "saving_aed", overlay: false };
  const root = $("#fleet-tool");
  root.innerHTML = `<div class="sky-controls"><div id="f-arch"></div><div id="f-demand"></div><div id="f-view"></div></div>
    <div class="panel chart" id="f-chart"></div>
    <div class="panel" id="f-verdicts" style="margin-top:24px"></div>`;
  segmented($("#f-arch"), "Network", Object.entries(ARCH).map(([value, html]) => ({ value, html })), state.archetype, (v) => { state.archetype = v; render(); });
  segmented($("#f-demand"), "Light parcels per day", des.design.demand_levels.map((d: number, i: number) => ({ value: String(d), html: `<span data-claim="config:protocol.yml#/des/demand_levels/${i}|int">${d}</span>` })), String(state.demand), (v) => { state.demand = Number(v); render(); });
  segmented($("#f-view"), "Count which costs?", [{ value: "saving_aed", html: "Running costs only" }, { value: "after_fixed_aed", html: "Including the drones" }], state.view, (v) => { state.view = v; render(); });

  function render() {
    const rows = des.cells
      .map((c: any, k: number) => ({ ...c, k }))
      .filter((c: any) => c.archetype === state.archetype && c.demand === state.demand && c.weather === "observed"
        && c.envelope === "conservative" && c.grounding === 0 && simulatedAllowed(c.n, executed));
    const baseIndex = des.baseline.findIndex((b: any) => b.archetype === state.archetype && b.demand === state.demand);
    const base = des.baseline[baseIndex];
    const after = state.view === "after_fixed_aed";
    const value = (c: any) => c[state.view];
    const ci = (c: any) => c.saving_ci.map((v: number) => v - (after ? c.saving_aed - c.after_fixed_aed : 0));
    const analytic = state.overlay && !after ? des.gap.map((g: any, k: number) => ({ ...g, k })).filter((g: any) => g.archetype === state.archetype && g.demand === state.demand) : [];

    const W = 760, H = 420, M = { l: 78, r: 24, t: 16, b: 52 };
    const xs = [...rows.map((c: any) => c.on_time_urgent_pct), base.on_time_urgent * 100];
    const ys = [0, ...rows.flatMap(ci), ...analytic.map((g: any) => g.analytic_saving_aed)];
    const [x0] = extent(xs) as [number, number];
    const [y0, y1] = extent(ys) as [number, number];
    const x = scaleLinear([Math.floor(x0 - 0.5), 100.4], [M.l, W - M.r]);
    const pad = (y1 - y0) * 0.08 || 1;
    const y = scaleLinear([y0 - pad, y1 + pad], [H - M.b, M.t]).nice();
    const grid = y.ticks(6).map((t) => `<g class="grid"><line x1="${M.l}" x2="${W - M.r}" y1="${y(t)}" y2="${y(t)}"/></g><text x="${M.l - 8}" y="${y(t) + 4}" text-anchor="end">${format(t, "aedk").replace("AED ", "")}</text>`).join("")
      + x.ticks(6).filter((t) => t <= 100).map((t) => `<text x="${x(t)}" y="${H - M.b + 20}" text-anchor="middle">${t}%</text>`).join("");
    const bx = x(base.on_time_urgent * 100);
    const points = rows.map((c: any) => {
      const px = x(c.on_time_urgent_pct), py = y(value(c));
      const [lo, hi] = ci(c);
      const crowded = rows.some((o: any) => o !== c && x(o.on_time_urgent_pct) > px && x(o.on_time_urgent_pct) - px < 30 && Math.abs(y(value(o)) - py) < 14);
      return `<g class="point" data-sim-n="${c.n}"><line x1="${px}" x2="${px}" y1="${y(lo)}" y2="${y(hi)}" stroke="#29204d" stroke-width="1.5"/>${marker(c.policy, px, py, c.service_feasible)}<text x="${crowded ? px - 11 : px + 11}" y="${py + 4}" text-anchor="${crowded ? "end" : "start"}">${c.n}</text><title>${POLICY[c.policy]}, ${c.n} drone${c.n > 1 ? "s" : ""}</title></g>`;
    }).join("");
    const lines = analytic.map((g: any) => `<g class="overlay"><line x1="${M.l}" x2="${W - M.r}" y1="${y(g.analytic_saving_aed)}" y2="${y(g.analytic_saving_aed)}" stroke="#0e6e7e" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${M.l + 6}" y="${y(g.analytic_saving_aed) - 4}">estimate, ${g.n}</text></g>`).join("");

    const best = [...rows].sort((a: any, b: any) => value(b) - value(a));
    const feasible = best.filter((c: any) => c.service_feasible);
    const takeaway = !best.some((c: any) => value(c) > 0)
      ? `${after ? "Once the drones are paid for, every" : "Even on running costs, every"} simulated option costs more than road alone.`
      : !feasible.some((c: any) => value(c) > 0)
        ? "Some options look cheaper, but none of those is as punctual as road."
        : `Best option that stays punctual: ${POLICY[feasible[0].policy].toLowerCase()} with <span data-noclaim="id">${feasible[0].n}</span> drone${feasible[0].n > 1 ? "s" : ""}, ${num("des.json", ["cells", feasible[0].k, state.view], value(feasible[0]), "aedk")} a year better than road.`;

    const name = (c: any) => `${POLICY[c.policy]}, <span data-noclaim="id">${c.n}</span> drone${c.n > 1 ? "s" : ""}`;
    const cells = (c: any) => `<td>${num("des.json", ["cells", c.k, state.view], value(c), "aedk")}</td><td>${num("des.json", ["cells", c.k, "on_time_urgent"], c.on_time_urgent, "pct1", true)}</td><td>${c.service_feasible ? "✓ As punctual as road" : "✕ Less punctual"}</td>`;
    $("#f-chart").innerHTML = `<div class="panel-head">${badge("simulated")}${after ? "" : `<label class="check"><input type="checkbox" id="f-overlay" ${state.overlay ? "checked" : ""}> Overlay the closed-form estimate</label>`}</div>
      <p class="takeaway-line" id="f-takeaway">${takeaway}</p>
      <div class="wide-only" role="img" aria-label="Scatter chart of yearly money against road only, by share of urgent parcels on time, for each policy and fleet size. The table below lists every value.">
        <svg viewBox="0 0 ${W} ${H}" data-noclaim="axis">
          ${grid}
          <line x1="${M.l}" x2="${W - M.r}" y1="${y(0)}" y2="${y(0)}" stroke="#29204d" stroke-width="2"/>
          ${lines}${points}
          <path d="M${bx} ${y(0) - 11}L${bx + 11} ${y(0)}L${bx} ${y(0) + 11}L${bx - 11} ${y(0)}Z" fill="#29204d"/><text x="${bx - 14}" y="${y(0) - 8}" text-anchor="end" font-weight="600">Road only</text>
          <text x="${(M.l + W - M.r) / 2}" y="${H - 8}" text-anchor="middle">Urgent parcels delivered on time →</text>
          <text transform="translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)" text-anchor="middle">AED a year against road →</text>
        </svg>
      </div>
      <ol class="mobile-only ranked">${best.map((c: any) => `<li data-sim-n="${c.n}"><span>${name(c)}<br><span class="note">${num("des.json", ["cells", c.k, "on_time_urgent"], c.on_time_urgent, "pct1", true)} urgent on time ${c.service_feasible ? "✓" : "✕"}</span></span>${num("des.json", ["cells", c.k, state.view], value(c), "aedk")}</li>`).join("")}</ol>
      <ul class="legend"><li>● Drone first</li><li>■ Cheapest on time</li><li>▲ Drone for urgent only</li><li>◆ Road only</li><li>Numbers are drones</li><li>Hollow: less punctual than road</li></ul>
      <p class="note">The cheapest-on-time rule judges one parcel at a time: it often books a courier rather than start a new van run, leaving fewer couriers for the next urgent parcel. Being clever per parcel can be worse for the day.</p>
      ${state.overlay && !after ? `<p class="note">${badge("analytic")} Dashed lines are the closed-form running-cost saving for urgent parcels only. It ignores van availability and wrong weather guesses.</p>` : ""}
      <p class="note">Weather as recorded, cautious tolerance, no grounding. Bars show ninety-five percent intervals over ${num("des.json", ["design", "seeds"], des.design.seeds, "int", true)} random years. Road alone delivers ${num("des.json", ["baseline", baseIndex, "on_time_urgent"], base.on_time_urgent, "pct1", true)} of urgent parcels on time.${after ? " Drone purchase is spread over the planned years and the yearly fixed cost is added, both at middle values." : ""}</p>
      <details class="table"><summary>Show the table</summary><div class="scroll-x"><table class="data"><thead><tr><th scope="col">Option</th><th scope="col">Against road, a year</th><th scope="col">Urgent on time</th><th scope="col">Punctuality test</th></tr></thead>
        <tbody>${best.map((c: any) => `<tr data-sim-n="${c.n}"><th scope="row">${name(c)}</th>${cells(c)}</tr>`).join("")}</tbody></table></div></details>`;
    $<HTMLInputElement>("#f-overlay")?.addEventListener("change", (e) => { state.overlay = (e.target as HTMLInputElement).checked; render(); $("#f-overlay").focus(); });
  }

  $("#f-verdicts").innerHTML = `<div class="panel-head"><h3>The simulated verdicts</h3>${badge("simulated")}</div>
    <p>Each verdict covers every simulated demand level crossed with tested prices, fixed costs, cost of capital and years.</p>
    <table class="data stack"><thead><tr><th scope="col">Network</th><th scope="col">Weather tolerance</th><th scope="col">Days grounded</th><th scope="col">Verdict</th><th scope="col">Combinations where investing wins</th></tr></thead>
    <tbody>${des.verdicts.map((v: any, k: number) => `<tr><th scope="row">${ARCH[v.archetype]}</th><td data-label="Weather tolerance">${ENVELOPE[v.envelope]}</td><td data-label="Days grounded" data-noclaim="id">${v.grounding_days}</td>
      <td data-label="Verdict"><span class="v-${v.verdict}"><span aria-hidden="true">${VERDICT_ICON[v.verdict]} </span><b>${VERDICT_WORD[v.verdict]}</b></span></td>
      <td data-label="Investing wins in">${num("des.json", ["verdicts", k, "invest"], v.invest, "int")} of ${num("des.json", ["verdicts", k, "combinations"], v.combinations, "int", true)}</td></tr>`).join("")}</tbody></table>`;
  render();
}
