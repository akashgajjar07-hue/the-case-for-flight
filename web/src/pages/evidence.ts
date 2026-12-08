import { initShell, ready } from "../site/shell.ts";
import { $, esc, load, num } from "../dom.ts";
import "./evidence.css";

const LABEL: Record<string, [string, string]> = {
  c_time: ["Driver and vehicle time", "aed"], c_km: ["Road cost per km", "d1"], h: ["Handling per parcel", "aed"], c_d: ["Cost per drone flight", "aed"],
  p_fb: ["Share of flights that turn back", "pct1"], unit_capex: ["Price of one drone", "aedk"], hub_capex: ["One-off hub cost", "aedk"],
  fixed_opex: ["Yearly fixed cost of the drone service", "aedk"], discount: ["Cost of capital", "pct0"], horizon: ["Years of operation", "int"],
  urgent_share: ["Share of parcels that are urgent", "pct0"], detour: ["Drone path compared with a straight line", "d1"], drone_speed: ["Drone cruise speed, metres a second", "int"],
  late_penalty: ["Charge per late parcel (reported separately)", "aed"],
};

async function main() {
  initShell();
  const [site, method] = await Promise.all([load("site.json"), load("method.json")]);
  const a = site.assumptions;
  $("#assumption-table").innerHTML = `<table class="data"><thead><tr><th scope="col">Assumption</th><th scope="col">Low</th><th scope="col">Middle</th><th scope="col">High</th><th scope="col">Class</th></tr></thead><tbody>${Object.entries(LABEL).filter(([k]) => a[k]).map(([k, [label, fmt]]) =>
    `<tr><th scope="row">${label}</th>${a[k].map((v: number, i: number) => `<td>${num("site.json", ["assumptions", k, i], v, fmt as any, true)}</td>`).join("")}<td><span class="prov assumption" data-prov="assumption">Assumption</span></td></tr>`).join("")}</tbody></table>`;
  $("#manifest").innerHTML = `<table class="data" data-noclaim="source"><thead><tr><th scope="col">Dataset</th><th scope="col">Publisher</th><th scope="col">Licence</th><th scope="col">Rows</th></tr></thead><tbody>${method.manifest.map((m: any) => `<tr><td>${esc(m.dataset_id)}</td><td>${esc(m.publisher)}</td><td>${esc(m.licence)}</td><td>${m.rows}</td></tr>`).join("")}</tbody></table>`;
  $("#sources").innerHTML = `<table class="data" data-noclaim="source"><thead><tr><th scope="col">Source</th><th scope="col">Status</th><th scope="col">How checked</th></tr></thead><tbody>${method.sources.map((s: any) => `<tr><td>${esc(s.source)}</td><td>${esc(s.status)}</td><td>${esc(String(s.how_checked).toLowerCase().replace(/_/g, " "))}</td></tr>`).join("")}</tbody></table>`;
  // highlight the section in view
  const links = [...document.querySelectorAll<HTMLAnchorElement>(".toc a")];
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) links.forEach((l) => l.toggleAttribute("aria-current", l.hash === `#${e.target.id}`)); }), { rootMargin: "-30% 0px -60% 0px" });
  document.querySelectorAll(".article > section").forEach((s) => io.observe(s));
  ready();
}
main();
