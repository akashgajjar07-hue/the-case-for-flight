import { $, esc } from "./dom.ts";

const FILES: Record<string, [string, string, string]> = {
  "decide.json": ["D: analyst assumptions, with A/B weather and road inputs", "Analytic estimate", "results/grid/summary/"],
  "des.json": ["E: synthetic shipments under D assumptions", "Simulated", "results/des/summary/"],
  "exposure.json": ["A: observed airport reports (envelope thresholds are D)", "Observed record", "results/exposure/summary/"],
  "sensitivity.json": ["D: analyst assumptions", "Analytic estimate", "results/sensitivity/summary/"],
  "site.json": ["D: summary of grid results", "Analytic estimate", "results/grid/summary/"],
  "method.json": ["Build record", "Build record", "research/ and results/audit/"],
  "replay.json": ["E: synthetic shipments", "Simulated", "seeded replay"],
};

export function initEvidence() {
  const drawer = document.createElement("dialog");
  drawer.id = "evidence-drawer";
  drawer.setAttribute("aria-label", "Evidence for this number");
  document.body.append(drawer);
  document.addEventListener("click", (event) => {
    const el = (event.target as Element).closest<HTMLElement>("button.ev");
    if (!el) return;
    const claim = el.dataset.claim!;
    const [ref] = claim.replace(/^\w+:/, "").split("|");
    const [file, key] = ref.split("#");
    const [cls, kind, source] = FILES[file] ?? ["D: assumption", "Assumption", "config/"];
    drawer.innerHTML = `<form method="dialog"><button class="close" aria-label="Close evidence">Close</button></form>
      <h2>Where this number comes from</h2>
      <p class="big" data-noclaim="echo">${esc(el.textContent ?? "")}</p>
      <dl><dt>Evidence class</dt><dd>${cls}</dd><dt>Kind of result</dt><dd>${kind}</dd>
      <dt>File and key</dt><dd data-noclaim="path"><code>data/${esc(file)}${esc(key)}</code></dd>
      <dt>Produced from</dt><dd data-noclaim="path">${source}</dd>
      <dt>Costs and demand</dt><dd>Analyst-defined experimental assumptions, not verified UAE market costs.</dd></dl>`;
    drawer.showModal();
  });
  drawer.addEventListener("click", (e) => { if (e.target === drawer) drawer.close(); });
  $("body").classList.add("evidence-ready");
}
