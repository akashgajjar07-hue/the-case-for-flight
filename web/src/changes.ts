import { badge, load, num, $ } from "./dom.ts";
import { lookup, type Selection } from "./decide.ts";
import { format } from "./format.ts";
import { cfg } from "./invest.ts";
import { ARCH, ENVELOPE, INPUT_LABEL, VERDICT_ICON, VERDICT_WORD, onSelection, selection } from "./state.ts";

const SHORT: Record<string, string> = { ROAD_WINS: "Road", INFEASIBLE_SERVICE: "No fleet", INSUFFICIENT_EVIDENCE: "Unsure", CONDITIONALLY_POSITIVE: "Invest" };
const DECISION: Record<string, string> = { INVEST: "Invest", NO_GAIN: "Road", NO_FEASIBLE_SERVICE: "No fleet" };

export async function initChanges(site: any, ctx: { decide: any; index: Map<string, number>; col: Record<string, number> }) {
  const sensitivity = await load("sensitivity.json");
  const root = $("#changes-tool");
  const { decide, index, col } = ctx;
  const a = site.assumptions;

  function neighbours() {
    const rows: [string, keyof Selection, (string | number)[], (v: any, i: number) => string][] = [
      ["Parcels per day", "ed", site.eligible_per_day.map((_: number, i: number) => i), (_, i) => cfg(`eligible_per_day/values/${i}`, site.eligible_per_day[i], "int")],
      ["Urgent share", "urgent", [0, 1, 2], (_, i) => cfg(`inputs/urgent_share/values/${i}`, a.urgent_share[i], "pct0")],
      ["Road cost", "road", [0, 1, 2], (_, i) => ["Low", "Mid", "High"][i]],
      ["Drone fixed cost", "opex", [0, 1, 2], (_, i) => cfg(`inputs/fixed_opex/values/${i}`, a.fixed_opex[i], "aedk")],
      ["Days grounded", "grounding", decide.grounding, (_, i) => cfg(`grounding/days/${i}`, decide.grounding[i], "int")],
      ["Weather tolerance", "envelope", Object.keys(ENVELOPE), (v) => ENVELOPE[v]],
      ["Network", "archetype", Object.keys(ARCH), (v) => (v === "compact_urban" ? "Urban" : "Industrial")],
    ];
    return rows.map(([label, key, values, show]) => `<div class="tornado-row"><span>${label}</span><span class="cells-row">${values.map((v, i) => {
      const verdict = decide.rows[lookup(index, { ...selection, [key]: v } as Selection)][col.verdict];
      const current = selection[key] === v;
      return `<span class="vcell v-${verdict}" ${current ? 'style="border-width:3px;background:var(--lavender)" aria-current="true"' : ""}>${show(v, i)}<br><span aria-hidden="true">${VERDICT_ICON[verdict]} </span>${SHORT[verdict]}<span class="sr-only"> (${VERDICT_WORD[verdict]})</span></span>`;
    }).join("")}</span></div>`).join("");
  }

  function tornado() {
    const block = sensitivity[selection.archetype].one_at_a_time;
    const rows = block.inputs.filter((r: any) => r.swing > 0).slice(0, 9);
    const max = rows[0].swing;
    const name = (r: any) => INPUT_LABEL[r.input] ?? r.label;
    return rows.map((r: any) => {
      const k = block.inputs.indexOf(r);
      const decisions = [...new Set(r.results.map((x: any) => DECISION[x.decision]))].join(" / ");
      return `<div class="tornado-row"><span>${name(r)}</span><span><span class="mix" style="height:16px;border:0;margin:0"><i class="m-gain" style="width:${Math.max((100 * r.swing) / max, 1)}%"></i></span>
        <span class="note">moves value by ${num("sensitivity.json", [selection.archetype, "one_at_a_time", "inputs", k, "swing"], r.swing, "aedk")} · outcome: ${decisions}</span></span></div>`;
    }).join("");
  }

  const joint = () => {
    const j = sensitivity[selection.archetype].joint;
    const n = (key: string) => (j.counts[key] ? num("sensitivity.json", [selection.archetype, "joint", "counts", key], j.counts[key], "int") : format(0, "int"));
    const zero = (key: string) => (j.counts[key] ? n(key) : "none");
    return `Moving the three biggest levers together (${j.inputs.map((x: string) => INPUT_LABEL[x].toLowerCase()).join(", ")}): of ${num("sensitivity.json", [selection.archetype, "joint", "combinations"], j.combinations, "int")} combinations, investing wins in ${zero("INVEST")}.`;
  };

  function render() {
    const open = $<HTMLDetailsElement>("#tornado-details")?.open ?? false;
    root.innerHTML = `<div class="changes">
      <div><div class="panel"><div class="panel-head"><h3>Change one thing from your selection</h3>${badge("analytic")}</div>${neighbours()}
        <p class="note">Each box is the verdict if only that input changed. The highlighted box is your current choice above.</p></div>
        <details class="table panel" id="tornado-details" style="margin-top:16px" ${open ? "open" : ""}><summary>Which inputs move the money most (${ARCH[selection.archetype].toLowerCase()}, middle case)</summary>${tornado()}<p class="note">${joint()}</p></details></div>
      <div class="panel"><h3>Find this out first</h3><p class="note">How often changing each input alone changed a verdict, across all scenario cells.</p>
        <ol class="ranked">${site.flip_ranking.slice(0, 8).map((r: any, i: number) => `<li><span>${INPUT_LABEL[r.input]}</span>${num("site.json", ["flip_ranking", i, "share"], r.share, "pct0")}</li>`).join("")}</ol></div>
    </div>`;
  }
  onSelection(render);
  render();
}
