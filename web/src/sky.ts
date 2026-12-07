import { $, $$, badge, esc, load, num, reducedMotion, segmented } from "./dom.ts";
import { cfg } from "./invest.ts";
import { ENVELOPE, STATION_NAME } from "./state.ts";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const HOURS = Array.from({ length: 12 }, (_, i) => `${String(i + 8).padStart(2, "0")}`);
const REASONS: Record<string, string> = {
  temp_high: "Heat above the limit", wind: "Wind", visibility: "Poor visibility", dust: "Dust", haze: "Haze",
  gust: "Gusts", precip: "Rain", fog: "Fog or mist", thunder: "Thunderstorm", temp_low: "Cold",
};
const TAGS: Record<string, string> = {
  VERIFIED: "checked at source", SNIPPET: "search excerpt only", "NOT RE-CHECKED": "not re-checked",
};

/** Share of hours open → colour: ink (closed) through violet to white (open). */
function shade(share: number): string {
  const stops: [number, number[]][] = [[0, [41, 32, 77]], [0.4, [116, 80, 232]], [0.75, [221, 214, 254]], [1, [255, 255, 255]]];
  const i = Math.max(1, stops.findIndex(([at]) => share <= at));
  const [a, from] = stops[i - 1], [b, to] = stops[i];
  const t = (share - a) / (b - a);
  return `rgb(${from.map((v, k) => Math.round(v + (to[k] - v) * t)).join(" ")})`;
}

export async function initSky(site: any) {
  const [exposure, des] = await Promise.all([load("exposure.json"), load("des.json")]);
  const state = { station: "OMAL", env: "conservative", month: 6, opex: 1, grounding: 2, shuffled: false };
  const root = $("#sky-tool");
  root.innerHTML = `<div class="sky-controls"><div id="s-station"></div><div id="s-env"></div></div>
    <div class="sky-grid"><div class="panel" id="s-heat"></div><div class="panel" id="s-runs"></div></div>
    <div class="sky-grid"><div class="panel" id="s-barcode"></div><div class="panel" id="s-h3"></div></div>
    <div class="sky-grid"><div class="panel" id="s-timeline"></div><div class="panel" id="s-meter"></div></div>
    <div class="panel" id="s-coverage"></div>`;

  segmented($("#s-station"), "Airport used as the weather record", Object.entries(STATION_NAME).map(([value, html]) => ({ value, html })), state.station, (v) => { state.station = v; render(); });
  segmented($("#s-env"), "Weather the aircraft can take", Object.entries(ENVELOPE).map(([value, html]) => ({ value, html })), state.env, (v) => { state.env = v; render(); });

  const st = () => exposure.stations[state.station][state.env];
  const p = (...rest: (string | number)[]) => ["stations", state.station, state.env, ...rest];

  function heat() {
    const s = st();
    const top = Object.entries(s.block_reasons as Record<string, number>).sort((a, b) => b[1] - a[1])[0][0];
    const cells = MONTHS.map((m, r) => `<span>${m}</span>${HOURS.map((h, c) => `<span class="cell ${s.month_hour_unknown[r][c] > 0.01 ? "unk" : ""}" style="background-color:${shade(s.month_hour_pass[r][c])}" title="${m} ${h}:00"></span>`).join("")}`).join("");
    const strip = MONTHS.map((m, r) => `<button type="button" class="month" data-month="${r}" aria-pressed="${r === state.month}"><b>${m}</b><span aria-hidden="true">${HOURS.map((_, c) => `<i style="background:${shade(s.month_hour_pass[r][c])}"></i>`).join("")}</span></button>`).join("");
    const drill = `<ul class="drill">${HOURS.map((h, c) => `<li><span data-noclaim="axis">${h}:00</span>${num("exposure.json", p("month_hour_pass", state.month, c), s.month_hour_pass[state.month][c], "pct0", true)} open</li>`).join("")}</ul>`;
    $("#s-heat").innerHTML = `<div class="panel-head"><h3>When the weather test passes</h3>${badge("observed")}</div>
      <p class="takeaway-line">Open for ${num("exposure.json", p("pass_share"), s.pass_share, "pct0")} of daytime operating hours. The most common reason to close: ${REASONS[top].toLowerCase()}.</p>
      <div class="wide-only" role="img" aria-label="Grid of months by hours of the day. Darker squares were open less often. A table with every value follows.">
        <div class="heat"><span></span>${HOURS.map((h) => `<span data-noclaim="axis">${h}</span>`).join("")}${cells}</div></div>
      <div class="mobile-only"><div class="months">${strip}</div><p class="note">Hours in ${MONTHS[state.month]}:</p>${drill}</div>
      <div class="ramp"><span>Mostly closed</span><i></i><span>Always open</span></div>
      <details class="table"><summary>Show the table</summary><div class="scroll-x"><table class="data"><caption class="sr-only">Share of hours passing, by month and starting hour</caption>
        <thead><tr><th scope="col">Month</th>${HOURS.map((h) => `<th scope="col" data-noclaim="axis">${h}</th>`).join("")}</tr></thead>
        <tbody>${MONTHS.map((m, r) => `<tr><th scope="row">${m}</th>${HOURS.map((_, c) => `<td>${num("exposure.json", p("month_hour_pass", r, c), s.month_hour_pass[r][c], "pct0", true)}</td>`).join("")}</tr>`).join("")}</tbody></table></div></details>`;
    $$("#s-heat .month").forEach((b) => b.addEventListener("click", () => { state.month = Number(b.dataset.month); heat(); $(`#s-heat .month[data-month="${state.month}"]`).focus(); }));
  }

  function runs() {
    const s = st();
    const obs = s.runs_observed, per = s.runs_permuted;
    const max = Math.max(...obs.run_histogram_per_year, ...per.run_histogram_per_year);
    const bins: string[] = exposure.run_bins;
    const bars = bins.map((bin, i) => {
      const y = i * 30 + 4;
      const w = (v: number) => (v / max) * 230;
      return `<text x="0" y="${y + 15}">${bin} h</text><rect x="64" y="${y}" width="${w(obs.run_histogram_per_year[i])}" height="11" rx="2" fill="#29204d"/><rect x="64" y="${y + 12}" width="${w(per.run_histogram_per_year[i])}" height="9" rx="2" fill="#fff" stroke="#29204d" stroke-dasharray="3 2"/>`;
    }).join("");
    $("#s-runs").innerHTML = `<div class="panel-head"><h3>Closures come in blocks</h3>${badge("observed")}</div>
      <div class="big-pair"><div>${num("exposure.json", p("runs_observed", "mean_run_h"), obs.mean_run_h, "d1")} hours<br>average closure as recorded</div>
        <div>${num("exposure.json", p("runs_permuted", "mean_run_h"), per.mean_run_h, "d1")} hours<br>if the same hours were shuffled across days</div></div>
      <div class="chart" role="img" aria-label="Closures per year by length, as recorded and shuffled. Recorded weather has more long closures."><svg viewBox="0 0 320 ${bins.length * 30 + 8}" data-noclaim="axis">${bars}</svg></div>
      <ul class="legend"><li><span class="swatch" style="background:var(--ink)"></span>As recorded</li><li><span class="swatch" style="border-style:dashed"></span>Shuffled</li></ul>
      <p class="note">Days with at least half the operating hours closed: ${num("exposure.json", p("runs_observed", "days_half_closed_per_year"), obs.days_half_closed_per_year, "int")} a year. Longest single closure: ${num("exposure.json", p("runs_observed", "max_run_h"), obs.max_run_h, "int")} operating hours.</p>`;
  }

  function barcode() {
    const b = exposure.barcode[state.station][state.env];
    const days: number = b.observed.length;
    const W = 10, H = 18, L = 36;
    // each observed cell keeps its hour (row) and moves to the day the shuffle gave its state
    const target = HOURS.map((_, h) => {
      const slots: Record<string, number[]> = {};
      b.permuted.forEach((row: number[], d: number) => (slots[row[h]] ??= []).push(d));
      return b.observed.map((row: number[]) => slots[row[h]].shift()!);
    });
    const rects = HOURS.map((_, h) => b.observed.map((row: number[], d: number) =>
      `<rect x="${L + d * W}" y="${h * H}" width="${W - 1.5}" height="${H - 2}" rx="1.5" data-move="${(target[h][d] - d) * W}" fill="${row[h] === 1 ? "#c5f3fa" : row[h] === 0 ? "#29204d" : "#5a5675"}"/>`).join("")).join("");
    $("#s-barcode").innerHTML = `<div class="panel-head"><h3>One July, hour by hour</h3>${badge("observed")}</div>
      <p>Each column is a day and each row an hour. Dark means the weather test failed. Shuffling keeps every hour's total but breaks up the bad days.</p>
      <div class="barcode" role="img" aria-label="July calendar of open and closed hours, as recorded or shuffled"><svg viewBox="0 0 ${L + days * W} ${12 * H}" data-noclaim="axis">${HOURS.map((h, i) => (i % 3 ? "" : `<text x="0" y="${i * H + 12}" font-size="9" fill="#29204d">${h}:00</text>`)).join("")}${rects}</svg></div>
      <div class="transport"><button type="button" class="button small" id="s-shuffle" aria-pressed="false">Shuffle the days</button><span class="note" id="s-shuffle-state" aria-live="polite">Showing July <span data-noclaim="id">${exposure.barcode_year}</span> as recorded.</span></div>`;
    state.shuffled = false;
    const button = $<HTMLButtonElement>("#s-shuffle");
    button.addEventListener("click", () => {
      state.shuffled = !state.shuffled;
      $$<SVGRectElement>("#s-barcode rect").forEach((r) => { r.style.transform = state.shuffled ? `translateX(${r.dataset.move}px)` : "none"; });
      button.textContent = state.shuffled ? "Put the days back" : "Shuffle the days";
      button.setAttribute("aria-pressed", String(state.shuffled));
      $("#s-shuffle-state").innerHTML = state.shuffled ? "Showing the same hours shuffled across days." : `Showing July <span data-noclaim="id">${exposure.barcode_year}</span> as recorded.`;
      if (reducedMotion()) $$<SVGRectElement>("#s-barcode rect").forEach((r) => { r.style.transition = "none"; });
    });
  }

  function h3() {
    const h = des.hypotheses.H3;
    const n = (key: string, fmt: "int" | "d1" = "int") => num("des.json", ["hypotheses", "H3", key], h[key], fmt);
    $("#s-h3").innerHTML = `<div class="panel-head"><h3>Did the blocks mean more rescue trips?</h3>${badge("simulated")}</div>
      <p class="takeaway-line">No. We expected real, clustered weather to cause bigger fallback peaks than shuffled weather. It did not.</p>
      <p>Compared across ${n("cells")} matched cases, busy-day fallback trips were lower with recorded weather in ${n("ci_below_zero")}, higher in ${n("ci_above_zero")}, and not clearly different in ${n("ci_includes_zero")}. The average gap was ${n("mean_diff", "d1")} trips on a busy day.</p>
      <p class="note">Why: the dispatcher assumes the last hour's weather continues. Shuffled weather changes more often, so that guess is wrong more often and more flights turn back. The result depends on that simulation rule.</p>`;
  }

  function timeline() {
    $("#s-timeline").innerHTML = `<h3>Weather is not the only thing that closes the sky</h3>
      <p class="note">Dated public events, with how each was checked. No official instrument lifting the suspension was located, so current regulatory status is Unknown.</p>
      <ol class="timeline" tabindex="0" aria-label="Regulatory timeline" data-noclaim="source">${exposure.timeline.map((t: any) => `<li><time>${esc(t.date)}</time>${esc(t.event)} <span class="tag">${esc(TAGS[t.tag] ?? t.tag.toLowerCase())}</span></li>`).join("")}</ol>`;
  }

  function meter() {
    const row = exposure.idle_cost[state.opex];
    const day = row.days[state.grounding];
    const max = Math.max(...row.days.map((d: any) => d.idle_cost), 1);
    const h4 = site.hypotheses.H4;
    $("#s-meter").innerHTML = `<div class="panel-head"><h3>A grounded drone still costs money</h3>${badge("analytic")}</div>
      <div id="s-m-opex"></div><div id="s-m-days"></div>
      <p class="saving loss">${num("exposure.json", ["idle_cost", state.opex, "days", state.grounding, "idle_cost"], day.idle_cost, "aedk")}</p>
      <p>of fixed cost accrues while nothing flies.</p>
      <div class="meter" role="img" aria-label="Idle fixed cost relative to the longest grounding tested"><i style="width:${(100 * day.idle_cost) / max}%"></i></div>
      <p class="note">The longer cases are stress scenarios informed by the dated 2026 UAE suspension timeline, not measured durations for any operator.</p>
      <p>Among ${num("site.json", ["hypotheses", "H4", "marginal_rows"], h4.marginal_rows, "int")} marginally profitable combinations, the long grounding scenario turned ${num("site.json", ["hypotheses", "H4", "reversed_share"], h4.reversed_share, "pct0")} into losses. We had predicted all of them.</p>`;
    segmented($("#s-m-opex"), "Yearly fixed cost of running drones", site.assumptions.fixed_opex.map((v: number, i: number) => ({ value: String(i), html: cfg(`inputs/fixed_opex/values/${i}`, v, "aedk") })), String(state.opex), (v) => { state.opex = Number(v); meter(); });
    segmented($("#s-m-days"), "Days grounded", row.days.map((d: any, i: number) => ({ value: String(i), html: cfg(`grounding/days/${i}`, d.days, "int") })), String(state.grounding), (v) => { state.grounding = Number(v); meter(); });
  }

  function coverage() {
    const years: number[] = exposure.years;
    const low = exposure.coverage.filter((c: any) => c.class !== "Full").length;
    $("#s-coverage").innerHTML = `<h3>How complete is the record?</h3>
      <p>${num("exposure.json", ["reports_total"], exposure.reports_total, "int")} airport reports, <span data-noclaim="id">${years[0]}</span> to <span data-noclaim="id">${years[years.length - 1]}</span>. The thinnest station-year still covers ${num("exposure.json", ["min_coverage"], exposure.min_coverage, "pct1")} of operating hours${low ? ", and weaker years are flagged on the method page" : ", so no year was excluded"}.</p>
      <p class="note">An airport is a proxy for the weather a business site would see. It is not a measurement at that site, and passing this test does not mean a flight would be permitted.</p>`;
  }

  function render() { heat(); runs(); barcode(); }
  render(); h3(); timeline(); meter(); coverage();
}
