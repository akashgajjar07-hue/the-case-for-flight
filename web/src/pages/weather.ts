import { initShell, motionOff, onMotionChange, prov, ready, whenVisible } from "../site/shell.ts";
import { $, $$, esc, load, num, segmented } from "../dom.ts";
import "./weather.css";

const STATION: Record<string, string> = { OMAA: "Abu Dhabi", OMAL: "Al Ain" };
const LIMITS: Record<string, string> = { conservative: "Cautious limits", permissive: "Tolerant limits" };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH_START = (leap: boolean) => [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334].map((d, i) => d + (leap && i > 1 ? 1 : 0));
const OPEN = "#1756D1", CLOSED = "#16333D";

function reason(key: string, env: string, envelopes: Record<string, string>) {
  if (key === "temp_high") return `mostly heat above the ${envelopes[`${env}/temp_max_c`]} °C limit we assumed`;
  if (key === "wind") return `mostly wind above the ${envelopes[`${env}/wind_max_ms`]} metres a second we assumed`;
  return `mostly ${({ dust: "dust", visibility: "poor visibility", haze: "haze", gust: "gusts", precip: "rain", fog: "fog or mist", thunder: "thunderstorms" } as Record<string, string>)[key] ?? key}`;
}

/* ---------- hero conditions ---------- */
function initConditions() {
  const frame = $("#sky-frame");
  $(".cond-wind svg").innerHTML = Array.from({ length: 16 }, (_, i) => `<line x1="${(i * 37) % 90}" x2="${((i * 37) % 90) + 9 + (i % 3) * 3}" y1="${4 + ((i * 13) % 52)}" y2="${4 + ((i * 13) % 52)}" style="animation-delay:-${(i * 0.37) % 2.4}s"/>`).join("");
  $(".cond-dust svg").innerHTML = Array.from({ length: 70 }, (_, i) => `<circle cx="${(i * 53) % 100}" cy="${(i * 29) % 60}" r="${0.18 + (i % 4) * 0.08}" style="animation-delay:-${(i * 0.53) % 6}s"/>`).join("");
  $$<HTMLInputElement>("#conds input").forEach((input) => input.addEventListener("change", () => { frame.dataset.cond = input.value; }));
  whenVisible(frame, (v) => frame.classList.toggle("live", v && !motionOff()));
  onMotionChange((off) => frame.classList.toggle("live", !off));
}

/* ---------- paired bars from the verified Gate 1 values ---------- */
function pairs(gate1: any, exposure: any, envelopes: Record<string, string>) {
  const h = (st: string, env: string) => gate1.headlines.findIndex((x: any) => x.id === `pass_share_${st}_${env}`);
  const years: number[] = exposure.years;
  const rows = ["OMAA", "OMAL"].map((st) => {
    const bars = ["conservative", "permissive"].map((env) => {
      const i = h(st, env), v = gate1.headlines[i].value;
      return `<div class="pair-row"><span class="pair-label">${LIMITS[env]}</span><span class="pair-track"><i style="width:${v.pass * 100}%"></i></span>
        <span class="pair-value">${num("atmos/gate1.json", ["headlines", i, "value", "pass"], v.pass, "pct1", true)}</span></div>`;
    }).join("");
    const unk = gate1.headlines[h(st, "conservative")].value.unknown;
    const top = Object.entries(exposure.stations[st].conservative.block_reasons as Record<string, number>).sort((a, b) => b[1] - a[1])[0][0];
    return `<div class="pair"><h3>${STATION[st]} <span class="note">airport</span></h3>${bars}
      <p class="note">Under cautious limits, closures were ${reason(top, "conservative", envelopes)}. ${unk < 0.001 ? "Hours with missing reports: fewer than one in a thousand, shown separately and not counted as open." : ""}</p></div>`;
  }).join("");
  $("#pairs").innerHTML = `<div class="row">${prov("observed")}<span class="note">Airport records <span data-noclaim="id">${years[0]}</span> to <span data-noclaim="id">${years[years.length - 1]}</span>. The limits are our assumptions, not aircraft data.</span></div>
    <div class="pairs">${rows}</div>
    <div class="three-part"><div><h3>What this shows</h3><p>How often the airport weather sat inside each set of limits during working hours.</p></div>
      <div><h3>Why it matters</h3><p>Every closed hour pushes parcels back onto vans and couriers, so road capacity must stay.</p></div>
      <div><h3>What a planner would do</h3><p>Test how much heat and wind your aircraft can really take. That choice moves the answer most.</p></div></div>`;
}

/* ---------- month by hour ---------- */
function monthHour(exposure: any) {
  const s = { station: "OMAL", env: "conservative" };
  const root = $("#month-hour");
  root.innerHTML = `<div class="weave-controls"><div id="mh-station"></div><div id="mh-env"></div></div><div class="row">${prov("observed")}</div><div class="scroll-x" id="mh-grid"></div>
    <ul class="legend"><li><span class="swatch b0"></span>Under a quarter open</li><li><span class="swatch b1"></span>Up to half</li><li><span class="swatch b2"></span>Up to three quarters</li><li><span class="swatch b3"></span>Up to nine in ten</li><li><span class="swatch b4"></span>Nine in ten or more</li></ul>
    <p class="answer" id="mh-answer" aria-live="polite"></p>`;
  const bin = (v: number) => (v < 0.25 ? 0 : v < 0.5 ? 1 : v < 0.75 ? 2 : v < 0.9 ? 3 : 4);
  const draw = () => {
    const m = exposure.stations[s.station][s.env].month_hour_pass as number[][];
    $("#mh-grid").innerHTML = `<table class="mh"><caption class="sr-only">Share of hours inside the limits by month and hour, ${STATION[s.station]} airport, ${LIMITS[s.env].toLowerCase()}</caption>
      <thead><tr><th scope="col"><span class="sr-only">Month</span></th>${m[0].map((_, h) => `<th scope="col" data-noclaim="axis">${String(8 + h).padStart(2, "0")}<span class="wide-only">:00</span></th>`).join("")}</tr></thead>
      <tbody>${m.map((row, i) => `<tr><th scope="row">${MONTHS[i]}</th>${row.map((v, h) => `<td class="b${bin(v)}">${num("exposure.json", ["stations", s.station, s.env, "month_hour_pass", i, h], v, "pct0", true)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    let at = [0, 0];
    m.forEach((row, i) => row.forEach((v, h) => { if (v < m[at[0]][at[1]]) at = [i, h]; }));
    $("#mh-answer").innerHTML = `Least open: ${MONTHS[at[0]]}, in the hour from <span data-noclaim="axis">${String(8 + at[1]).padStart(2, "0")}:00</span>, at ${num("exposure.json", ["stations", s.station, s.env, "month_hour_pass", at[0], at[1]], m[at[0]][at[1]], "pct0", true)}. A drone service would lean on vans then.`;
  };
  segmented($("#mh-station"), "Airport", Object.entries(STATION).map(([value, html]) => ({ value, html })), s.station, (v) => { s.station = v; draw(); });
  segmented($("#mh-env"), "Weather limits", Object.entries(LIMITS).map(([value, html]) => ({ value, html })), s.env, (v) => { s.env = v; draw(); });
  // radio groups need names of their own, apart from the year view's
  $$<HTMLInputElement>("#mh-station input").forEach((i) => (i.name = "mh-station"));
  draw();
}

/* ---------- the year weave (canvas) ---------- */
async function initWeave(exposure: any) {
  const data = await load("atmos/weather_year.json");
  const years = Object.keys(data.stations.OMAA);
  const s = { station: "OMAL", year: years[years.length - 1], env: "conservative", month: 6 };
  $("#weave").innerHTML = `<div class="weave-controls"><div id="wv-station"></div><div id="wv-year"></div><div id="wv-env"></div></div>
    <div class="row">${prov("observed")}<span class="note" id="wv-note"></span></div>
    <div class="weave-pair"><p class="weave-label">Recorded</p><canvas id="wv-rec" aria-hidden="true"></canvas><p class="weave-label">Same hours, shuffled between days</p><canvas id="wv-shuf" aria-hidden="true"></canvas></div>
    <div class="months" id="wv-months" role="group" aria-label="Month">${MONTHS.map((m, i) => `<button type="button" class="chip-button" data-m="${i}" aria-pressed="${i === s.month}">${m}</button>`).join("")}</div>
    <ul class="legend"><li><span class="swatch" style="background:${OPEN};border-color:${OPEN}"></span>Inside the limits</li><li><span class="swatch" style="background:${CLOSED}"></span>Outside the limits</li><li><span class="swatch hatch"></span>No report</li></ul>
    <p class="answer" id="wv-answer">Bad hours bunch into bad days. Shuffled, the same closed hours scatter thinly across the year.</p>
    <details class="table"><summary>Show the hours for the selected month as text</summary><div class="scroll-x" id="wv-table"></div></details>`;
  segmented($("#wv-station"), "Airport", Object.entries(STATION).map(([value, html]) => ({ value, html })), s.station, (v) => { s.station = v; draw(); });
  segmented($("#wv-year"), "Year", years.map((y) => ({ value: y, html: `<span data-noclaim="id">${y}</span>` })), s.year, (v) => { s.year = v; draw(); });
  segmented($("#wv-env"), "Weather limits", Object.entries(LIMITS).map(([value, html]) => ({ value, html })), s.env, (v) => { s.env = v; draw(); });
  $$<HTMLButtonElement>("#wv-months button").forEach((b) => b.addEventListener("click", () => { s.month = Number(b.dataset.m); $$("#wv-months button").forEach((o) => o.setAttribute("aria-pressed", String(o === b))); draw(); }));

  function paint(canvas: HTMLCanvasElement, days: string[], from: number, to: number) {
    const w = canvas.clientWidth, rows = 12, cell = Math.max(2, w / (to - from)), h = Math.round(rows * Math.max(10, Math.min(cell, 18)));
    const dpr = Math.min(devicePixelRatio, 2);
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); canvas.style.height = `${h}px`;
    const g = canvas.getContext("2d")!;
    g.scale(dpr, dpr);
    const hatch = document.createElement("canvas"); hatch.width = hatch.height = 6;
    const hg = hatch.getContext("2d")!; hg.fillStyle = "#fff"; hg.fillRect(0, 0, 6, 6); hg.strokeStyle = "#47616A"; hg.beginPath(); hg.moveTo(0, 6); hg.lineTo(6, 0); hg.stroke();
    const pattern = g.createPattern(hatch, "repeat")!;
    const cw = w / (to - from), ch = h / rows, gap = cw > 6 ? 1 : 0;
    for (let d = from; d < to; d++) for (let r = 0; r < rows; r++) {
      const c = days[d][r];
      g.fillStyle = c === "1" ? OPEN : c === "0" ? CLOSED : pattern;
      g.fillRect((d - from) * cw, r * ch, cw - gap, ch - (ch > 6 ? 1 : 0));
    }
  }
  const hours = (row: string) => {
    const parts: string[] = [];
    let k = 0;
    while (k < row.length) {
      let j = k; while (j < row.length && row[j] === row[k]) j++;
      parts.push(`${row[k] === "1" ? "open" : row[k] === "0" ? "closed" : "no report"} ${String(8 + k).padStart(2, "0")}:00–${String(8 + j).padStart(2, "0")}:00`);
      k = j;
    }
    return parts.join(", ");
  };
  function draw() {
    const rec: string[] = data.stations[s.station][s.year][s.env].observed, shuf: string[] = data.stations[s.station][s.year][s.env].permuted;
    const narrow = $("#weave").clientWidth < 700;
    const starts = MONTH_START(rec.length === 366);
    const [from, to] = narrow ? [starts[s.month], s.month === 11 ? rec.length : starts[s.month + 1]] : [0, rec.length];
    paint($<HTMLCanvasElement>("#wv-rec"), rec, from, to);
    paint($<HTMLCanvasElement>("#wv-shuf"), shuf, from, to);
    $("#wv-months").classList.toggle("narrow", narrow);
    $("#wv-note").innerHTML = `${STATION[s.station]} airport, ${LIMITS[s.env].toLowerCase()}, ${narrow ? `${MONTHS[s.month]} ` : ""}<span data-noclaim="id">${s.year}</span>. Shuffle seed fixed so the view repeats.`;
    const a = starts[s.month], b = s.month === 11 ? rec.length : starts[s.month + 1];
    $("#wv-table").innerHTML = `<table class="data"><caption class="sr-only">Hours inside and outside the limits</caption><thead><tr><th scope="col">Day</th><th scope="col">Recorded</th><th scope="col">Shuffled</th></tr></thead><tbody>${rec.slice(a, b).map((row, i) => `<tr><th scope="row">${i + 1} ${MONTHS[s.month]}</th><td>${hours(row)}</td><td>${hours(shuf[a + i])}</td></tr>`).join("")}</tbody></table>`;
  }
  new ResizeObserver(() => draw()).observe($("#weave"));
  draw();
  document.documentElement.dataset.weave = "ready";
}

/* ---------- spells and the surprise ---------- */
function spells(exposure: any, gate1: any, des: any) {
  const st = "OMAL", env = "conservative";
  const i = gate1.headlines.findIndex((x: any) => x.id === `pass_share_${st}_${env}`);
  const v = gate1.headlines[i].value;
  const obs = exposure.stations[st][env].runs_observed.run_histogram_per_year as number[], per = exposure.stations[st][env].runs_permuted.run_histogram_per_year as number[];
  const bins: string[] = exposure.run_bins, max = Math.max(...obs, ...per);
  const W = 520, bw = W / bins.length;
  const bars = bins.map((b, k) => {
    const x = k * bw, ho = (obs[k] / max) * 150, hp = (per[k] / max) * 150;
    return `<rect x="${x + 6}" y="${170 - ho}" width="${bw / 2 - 8}" height="${ho}" rx="2" fill="${CLOSED}"/><rect x="${x + bw / 2}" y="${170 - hp}" width="${bw / 2 - 8}" height="${hp}" rx="2" fill="#fff" stroke="${CLOSED}" stroke-dasharray="3 2"/><text x="${x + bw / 2}" y="190" text-anchor="middle">${b} h</text>`;
  }).join("");
  $("#spell-chart").innerHTML = `<div class="row">${prov("observed")}<span class="note">Al Ain airport</span></div>
    <div class="spell-big"><div><b>${num("atmos/gate1.json", ["headlines", i, "value", "mean_closure_h"], v.mean_closure_h, "d1", true)} h</b><span>average closed spell, recorded</span></div><div><b>${num("atmos/gate1.json", ["headlines", i, "value", "mean_closure_shuffled_h"], v.mean_closure_shuffled_h, "d1", true)} h</b><span>if the same hours were shuffled</span></div></div>
    <svg class="la spell-svg" viewBox="0 0 ${W} 200" role="img" aria-label="Closed spells per year by length, recorded and shuffled. Recorded weather has more long spells." data-noclaim="axis">${bars}<line x1="0" x2="${W}" y1="170" y2="170" stroke="${CLOSED}"/></svg>
    <ul class="legend"><li><span class="swatch" style="background:${CLOSED}"></span>Recorded</li><li><span class="swatch" style="border-style:dashed;background:#fff"></span>Shuffled</li><li>Bars: spells a year, same bins for both</li></ul>
    <details class="table"><summary>Show the table</summary><table class="data"><thead><tr><th scope="col">Spell length</th><th scope="col">Recorded, a year</th><th scope="col">Shuffled, a year</th></tr></thead><tbody>${bins.map((b, k) => `<tr><th scope="row" data-noclaim="axis">${b} h</th><td>${num("exposure.json", ["stations", st, env, "runs_observed", "run_histogram_per_year", k], obs[k], "d1", true)}</td><td>${num("exposure.json", ["stations", st, env, "runs_permuted", "run_histogram_per_year", k], per[k], "d1", true)}</td></tr>`).join("")}</tbody></table></details>`;
  const k = gate1.headlines.findIndex((x: any) => x.id === "h3_fallback_peaks"), h3 = gate1.headlines[k].value;
  const g = (key: string) => num("atmos/gate1.json", ["headlines", k, "value", key], h3[key], "int", true);
  $("#surprise").innerHTML = `<p>We expected real, bunched-up bad weather to cause more backup courier trips on busy days than the same weather shuffled.</p>
    <p class="answer">It didn't. Recorded weather gave fewer backup trips in ${g("lower")} of ${g("of")} matched cases, more in ${g("higher")}, and no clear difference in ${g("unclear")}.</p>
    <p class="note">${prov("simulation")} Compared over many simulated years. We do not claim why this happened.</p>`;
  void des;
}

/* ---------- no-fly stress ---------- */
function nofly(exposure: any, gate1: any, site: any) {
  const s = { opex: 1, k: 2 };
  const ops = exposure.idle_cost as any[];
  const hk = gate1.headlines.findIndex((x: any) => x.id === "h4_reversed"), h4 = gate1.headlines[hk].value;
  $("#nofly").innerHTML = `<div class="nf-grid"><div><div id="nf-days"></div><div id="nf-opex"></div></div>
    <div><div class="year-strip" role="img" id="nf-strip" aria-label="Share of the year grounded"><i id="nf-fill"></i><span class="months-axis" aria-hidden="true">${MONTHS.map((m) => `<span>${m}</span>`).join("")}</span></div>
    <p class="nf-meter" id="nf-meter" aria-live="polite"></p></div></div>
    <p class="note">Stress scenarios informed by the 2026 UAE suspension timeline, not measured durations.</p>
    <div class="three-part"><div><h3>What this shows</h3><p>The yearly fixed cost keeps running while the fleet is grounded.</p></div>
      <div><h3>Why it matters</h3><p>In the ${num("atmos/gate1.json", ["headlines", hk, "value", "days"], h4.days, "int", true)}-day scenario, ${num("atmos/gate1.json", ["headlines", hk, "value", "k"], h4.k, "int", true)} of ${num("atmos/gate1.json", ["headlines", hk, "value", "of"], h4.of, "int", true)} barely profitable cases lost their value. ${prov("calculation")}</p></div>
      <div><h3>What a planner would do</h3><p>Only invest if the case survives a long grounding, or the contract can pause fixed costs.</p></div></div>`;
  const draw = () => {
    const row = ops[s.opex].days[s.k];
    $("#nf-fill").style.width = `${(row.days / 365) * 100}%`;
    $("#nf-strip").setAttribute("aria-label", "The grounded part of the year, shaded from January");
    $("#nf-meter").innerHTML = `<b>${num("exposure.json", ["idle_cost", s.opex, "days", s.k, "idle_cost"], row.idle_cost, "aedk", true)}</b> of fixed cost paid while nothing flies. ${prov("calculation")}<span class="note">Lost delivery savings come on top. The Decision Lab's no-fly test shows the full effect.</span>`;
  };
  segmented($("#nf-days"), "Days grounded", ops[0].days.map((d: any, i: number) => ({ value: String(i), html: num("exposure.json", ["idle_cost", 0, "days", i, "days"], d.days, "int", true) })), String(s.k), (v) => { s.k = Number(v); draw(); });
  segmented($("#nf-opex"), "Yearly fixed cost", ops.map((o: any, i: number) => ({ value: String(i), html: num("exposure.json", ["idle_cost", i, "opex"], o.opex, "aedk", true) })), String(s.opex), (v) => { s.opex = Number(v); draw(); });
  draw();
  void site;
}

/* ---------- regulatory timeline ---------- */
function timeline(exposure: any) {
  const kind = (e: string) => /GCAA (PDF|law)/.test(e) ? ["official", "Official document"] : /Secondary|Industry|blogs/i.test(e) ? ["secondary", "Secondary source"] : ["news", "News report"];
  const checked: Record<string, string> = { VERIFIED: "checked at source", FETCHED: "checked at source", SNIPPET: "search excerpt only", SECONDARY: "secondary only", "NOT RE-CHECKED": "not re-checked" };
  $("#timeline").innerHTML = exposure.timeline.map((t: any) => {
    const [cls, label] = kind(t.evidence);
    return `<li><time>${esc(t.date)}</time><p>${esc(t.event)}</p><p class="reg-meta"><span class="src ${cls}">${label}</span> ${esc(t.evidence)} · ${checked[t.tag] ?? esc(t.tag.toLowerCase())}</p></li>`;
  }).join("");
}

async function main() {
  initShell();
  initConditions();
  const [gate1, exposure, des, site] = await Promise.all([load("atmos/gate1.json"), load("exposure.json"), load("des.json"), load("site.json")]);
  const limits = await load("atmos/limits.json");
  const envelopes: Record<string, string> = {};
  for (const env of ["conservative", "permissive"]) for (const key of ["temp_max_c", "wind_max_ms"]) envelopes[`${env}/${key}`] = num("atmos/limits.json", [env, key], limits[env][key], "int", true);
  pairs(gate1, exposure, envelopes);
  monthHour(exposure);
  spells(exposure, gate1, des);
  nofly(exposure, gate1, site);
  timeline(exposure);
  let started = false;
  whenVisible($("#weave-band"), (v) => { if (v && !started) { started = true; initWeave(exposure); } });
  ready();
}
main();
