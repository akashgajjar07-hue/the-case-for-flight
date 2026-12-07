import "./styles.css";
import { $, esc, load, num } from "./dom.ts";
import { initEvidence } from "./evidence.ts";
import { ARCH } from "./state.ts";

const table = (caption: string, head: string[], rows: string[][], attrs = "") =>
  `<div class="scroll-x" tabindex="0" role="region" aria-label="${caption}"><table class="data" ${attrs}><caption class="sr-only">${caption}</caption><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;

async function main() {
  initEvidence();
  const [method, exposure, des, site] = await Promise.all(["method.json", "exposure.json", "des.json", "site.json"].map((f) => load(f)));
  const n = (file: string, pointer: (string | number)[], value: number, fmt: Parameters<typeof num>[3] = "int") => num(file, pointer, value, fmt, true);
  const d = des.design;
  const status = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

  const hypotheses: [string, string, string][] = [
    ["H1", "Taking a parcel off a van that still runs never pays.", `${status(site.hypotheses.H1.status)} (true by construction of the tested ranges)`],
    ["H2", "The break-even volume depends strongly on road cost, fixed cost and weather tolerance.", status(site.hypotheses.H2.status)],
    ["H3", "Real clustered weather causes bigger fallback peaks than shuffled weather.", status(des.hypotheses.H3.status)],
    ["H4", "A long grounding scenario reverses every marginal investment.", `${status(site.hypotheses.H4.status)}: reversed ${n("site.json", ["hypotheses", "H4", "reversed_share"], site.hypotheses.H4.reversed_share, "pct0")}`],
    ["H5", "A cost-aware dispatch rule beats both simpler rules.", `${status(des.hypotheses.H5.status)}: held in ${n("des.json", ["hypotheses", "H5", "cells_holding"], des.hypotheses.H5.cells_holding)} of ${n("des.json", ["hypotheses", "H5", "cells"], des.hypotheses.H5.cells)} cases`],
  ];

  const lanes = Object.entries<any>(method.lanes.archetypes).map(([key, a]) => [
    ARCH[key],
    n("method.json", ["lanes", "archetypes", key, "lanes"], a.lanes),
    n("method.json", ["lanes", "archetypes", key, "road_km", "median"], a.road_km.median, "d1"),
    n("method.json", ["lanes", "archetypes", key, "drone_km", "median"], a.drone_km.median, "d1"),
    n("method.json", ["lanes", "archetypes", key, "free_flow_min", "median"], a.free_flow_min.median, "d1"),
  ]);

  $("#method-body").innerHTML = `
    <h2>Pre-registered hypotheses</h2>
    <p>Written with their pass rules before any result was computed.</p>
    ${table("Hypotheses and outcomes", ["Id", "Prediction", "Outcome"], hypotheses)}

    <h2>Simulation design</h2>
    <p>${n("des.json", ["design", "runs"], d.runs)} simulated years, each with ${n("des.json", ["design", "seeds"], d.seeds)} random demand seeds per case. Fleet sizes actually run: <span data-noclaim="id">${d.executed_capacities.join(", ")}</span>. The same demand and weather are replayed under every dispatch rule.</p>

    <h2>Reference calculations</h2>
    <p>Hand-derived answers the code must reproduce.</p>
    <ul class="fixtures" data-noclaim="id">${method.tests.fixtures.map((f: any) => `<li><b>${esc(f.id)}</b> ${f.status === "passed" ? "✓ passed" : "✕ " + esc(f.status)}</li>`).join("")}</ul>

    <h2>Tests and independent checks</h2>
    <p>${n("method.json", ["tests", "passed"], method.tests.passed)} automated tests passed and ${n("method.json", ["tests", "failed"], method.tests.failed)} failed when this site was built. Deliberately planted faults caught: ${n("method.json", ["mutation", "killed"], method.mutation.killed)}. A separate script recalculated headline figures from raw simulation ledgers: ${method.recompute.all_match ? "all matched" : "mismatches remain"}.</p>
    ${table("Independent recomputation", ["Check", "Values compared", "Mismatches"], Object.entries<any>(method.recompute.checks).map(([k, v]) => [esc(k), n("method.json", ["recompute", "checks", k, "n"], v.n), n("method.json", ["recompute", "checks", k, "failed"], v.failed)]))}

    <h2>Frozen settings</h2>
    <p>These files were hashed before results were produced.</p>
    ${table("Configuration hashes", ["File", "SHA-256"], Object.entries<string>(method.hashes.files).map(([f, h]) => [`<code>config/${esc(f)}</code>`, `<code>${esc(h)}</code>`]), 'data-noclaim="code"')}

    <h2>Weather record coverage</h2>
    <p>A year counts as complete when at least ninety percent of operating hours have a recent report. Years under seventy percent would be excluded.</p>
    ${table("Coverage by station and year", ["Station", "Year", "Coverage", "Class"], exposure.coverage.map((c: any, i: number) => [esc(c.station), `<span data-noclaim="id">${c.year}</span>`, n("exposure.json", ["coverage", i, "coverage"], c.coverage, "pct1"), esc(c.class)]))}

    <h2>Road geometry</h2>
    <p>Distances from a drivable road network built from OpenStreetMap, summarised as distributions for two anonymised network types. No coordinates or routes are published. © OpenStreetMap contributors.</p>
    ${table("Median distances by network type", ["Network", "Facilities", "Road km", "Straight-line km", "Free-flow minutes"], lanes)}

    <h2>Data manifest</h2>
    ${table("Data files used", ["Dataset", "Publisher", "Rows", "Fetched", "SHA-256 (start)", "Licence note"], method.manifest.map((m: any) => [esc(m.dataset_id), esc(m.publisher), esc(String(m.rows ?? "")), esc(String(m.fetched).slice(0, 10)), `<code>${esc(String(m.sha256).slice(0, 12))}</code>`, esc(m.licence)]), 'data-noclaim="source"')}

    <h2>Regulatory timeline</h2>
    <p>Current status: Unknown. Each entry records how it was checked.</p>
    ${table("Regulatory events", ["Date", "Event", "Evidence", "Check"], exposure.timeline.map((t: any) => [esc(t.date), esc(t.event), esc(t.evidence), esc(t.tag.toLowerCase())]), 'data-noclaim="source"')}

    <h2>Source register</h2>
    <details class="table"><summary>Show all sources</summary>
    ${table("Sources consulted", ["Id", "Source", "How checked", "Status"], method.sources.map((s: any) => [esc(s.id), esc(s.source), esc(s.how_checked), esc(s.status)]), 'data-noclaim="source"')}</details>`;
  document.documentElement.dataset.ready = "true";
  if (location.hash) document.querySelector(location.hash)?.scrollIntoView();
}
main();
