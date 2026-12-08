// The dispatch board. Vehicles move only between exported event timestamps; nothing is interpolated beyond them.
import { initShell, motionOff, prov, ready } from "../site/shell.ts";
import { airPath, defs, depot, droneIcon, facility, roadPath, vanIcon } from "../site/lineart.ts";
import { $, $$, load, segmented } from "../dom.ts";
import "./network.css";

const FIRST = 7 * 60, LAST = 21 * 60;
const PLAN: Record<string, string> = { P0: "Vans and couriers only", P1: "Drone first", P2: "Lowest expected cost while on time", P3: "Drone only for urgent parcels" };
const clock = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(Math.floor(m % 60)).padStart(2, "0")}`;
const letter = (i: number) => "ABCDEFGH"[i];
const WHY: Record<string, string> = {
  batch_on_time: "The next scheduled van could arrive in time, so it went on the van.",
  courier_batch_too_slow: "The next van would have been late, so a courier took it.",
  late_earliest_arrival: "Nothing could meet the deadline, so it took whatever would arrive soonest.",
  no_road_resource: "No van or courier was free before the day ended.",
  drone_first: "This plan sends a parcel by drone whenever a drone can make the deadline.",
  drone_urgent_batch_too_slow: "It was urgent and the van would be late, so a drone was chosen.",
  cheapest_batch: "Of the options that could arrive in time, the van had the lowest expected cost.",
  cheapest_dedicated: "Of the options that could arrive in time, a courier had the lowest expected cost.",
  cheapest_drone: "Of the options that could arrive in time, a drone had the lowest expected cost.",
  gate_closed_at_launch: "At launch time the weather was outside the limits, so the choice was made again.",
  abort_weather: "The weather closed during the flight. The drone turned back and a courier was sent.",
  abort_other: "The flight ended early for a non-weather reason and a courier was sent.",
};
/** One line per plan, from the dispatch rule in the simulation (src/caseforflight/policies.py). */
const RULE: Record<string, string> = {
  P0: "The next scheduled van if it can arrive in time, otherwise a courier, otherwise whatever arrives soonest.",
  P1: "A drone whenever one can make the deadline; otherwise the same as vans and couriers only.",
  P2: "Among options that can arrive in time, the lowest expected cost, counting the risk of being late. Ties go to road.",
  P3: "A drone only for an urgent parcel the next van would deliver late; otherwise vans and couriers.",
};
const STATE: Record<string, [string, string]> = {
  waiting: ["◷", "Waiting"], van: ["▬", "On a van"], courier: ["▶", "With a courier"], drone: ["✈", "On a drone"], backup: ["↺", "Backup courier"],
  delivered: ["✓", "Delivered on time"], late: ["!", "Delivered late"], failed: ["✕", "Not delivered"], future: ["·", "Not yet booked"],
};

// fixed schematic positions: a depot and eight sites spread across the plan (not real places)
type Plan = { box: [number, number]; hub: [number, number]; sites: [number, number][] };
const WIDE: Plan = { box: [720, 460], hub: [150, 250], sites: [[330, 90], [470, 70], [620, 120], [660, 250], [600, 370], [450, 400], [300, 380], [420, 240]] };
// phones get a tall plan, so labels and vehicles stay readable
const TALL: Plan = { box: [360, 500], hub: [180, 440], sites: [[56, 268], [76, 160], [140, 66], [250, 60], [312, 150], [304, 262], [250, 346], [182, 200]] };

async function main() {
  initShell();
  const data = await load("replay.json");
  const gate1 = await load("atmos/gate1.json");
  const s = { policy: "P2", t: 9 * 60, playing: false, speed: 4, picked: 0 };
  const day = () => data.policies[s.policy];

  $("#board").innerHTML = `
    <div class="board-top">
      <div><div id="b-policy"></div><p class="rule" id="b-rule" aria-live="polite"></p></div>
      <div class="day-pick"><span class="label">Day</span><b><span data-noclaim="id">${data.date}</span></b><span class="note">The only day exported for this replay.</span></div>
    </div>
    <div class="transport" role="group" aria-label="Playback" data-noclaim="ui">
      <span class="clock" id="b-clock" aria-live="off" data-noclaim="axis">09:00</span>
      <button type="button" class="round" id="b-rewind" aria-label="Rewind to the start">⏮</button>
      <button type="button" class="round" id="b-back" aria-label="Back 15 minutes">−15</button>
      <button type="button" class="button small primary" id="b-play">Play</button>
      <button type="button" class="round" id="b-fwd" aria-label="Forward 15 minutes">+15</button>
      <div class="speeds" role="group" aria-label="Speed">${[1, 4, 16].map((x) => `<button type="button" class="chip-button" data-speed="${x}" aria-pressed="${x === s.speed}"><span data-noclaim="id">${x}</span>×</button>`).join("")}</div>
      <input type="range" id="b-time" min="${FIRST}" max="${LAST}" step="1" aria-label="Time of day">
    </div>
    <div class="board-grid">
      <div class="plan-card">
        <div class="row plan-head">${prov("simulation")}<span class="note">Schematic, not real routes. <span class="key-road">Road</span> <span class="key-air">Air</span></span></div>
        <svg class="la plan" id="b-plan" viewBox="0 0 720 460" role="img" aria-label="Schematic site plan: a depot and eight sites, with vans and couriers on roads and drones on air routes."></svg>
        <p class="weather-now" id="b-weather" aria-live="polite"></p>
      </div>
      <aside class="side">
        <div class="totals" id="b-totals" aria-live="polite"></div>
        <div class="parcel-card" id="b-card" aria-live="polite"></div>
      </aside>
    </div>
    <div class="gantt-card"><h2 class="h3">Who was doing what</h2><p class="note">One lane per vehicle. Hatched hours were outside the cautious weather limits, so no drone could launch. Select a parcel to mark its arrival and deadline.</p><div id="b-gantt"></div></div>
    <div class="tokens-card"><h2 class="h3">Today's parcels</h2><ul class="legend state-legend">${Object.entries(STATE).map(([k, [i, l]]) => `<li><span class="tok s-${k}" aria-hidden="true">${i}</span>${l}</li>`).join("")}</ul><ul class="tokens" id="b-tokens"></ul></div>
    <div class="compare-card"><h2 class="h3">Whole-day result: the same parcels under each plan</h2><p class="note">This covers the full day, whatever the clock above shows. The day's parcels, arrival times and deadlines are identical across plans (checked: ${gate1.replay_matched_across_rules ? "matched" : "not matched"}). Counts are tallied from the exported events.</p><div id="b-bars"></div><div id="b-compare"></div><p class="undelivered" id="b-undelivered"></p></div>
    <p class="note">${prov("simulation")} One day of one simulated year: an example, not an average. Per-parcel costs are not exported for this replay, so no running cost is shown.</p>`;

  segmented($("#b-policy"), "Dispatch plan", Object.entries(PLAN).map(([value, html]) => ({ value, html })), s.policy, (v) => { s.policy = v; s.picked = pickDefault(); rule(); gantt(); tokens(); draw(); compare(); });
  const slider = $<HTMLInputElement>("#b-time");

  /* state of a parcel at time t, from events only */
  const movesOf = (id: number) => day().moves.filter((m: any) => m.parcels.includes(id));
  function stateAt(p: any, t: number): string {
    if (t < p.arrive) return "future";
    if (p.delivered !== null && t >= p.delivered) return p.delivered > p.deadline ? "late" : "delivered";
    const m = movesOf(p.id).find((m: any) => t >= m.start && t <= m.end && !(m.kind === "drone" && m.aborted && t > (m.start + m.end) / 2));
    if (m) return m.kind === "drone" ? "drone" : m.fallback ? "backup" : m.kind === "van" ? "van" : "courier";
    if (p.delivered === null && t >= LAST) return "failed";
    return "waiting";
  }

  /* site plan */
  let plan = WIDE;
  const pathEls: SVGPathElement[] = [], airEls: SVGPathElement[] = [];
  function planBase() {
    plan = $("#b-plan").clientWidth < 520 ? TALL : WIDE;
    const HUB = plan.hub, SITES = plan.sites;
    const roads = SITES.map(([x, y]) => roadPath(HUB[0] + (plan === WIDE ? 30 : 0), HUB[1] - (plan === WIDE ? -10 : 30), x, y + 8, plan === WIDE ? 0.45 : 0.2));
    const airs = SITES.map(([x, y]) => airPath(HUB[0], HUB[1] - 40, x, y - 22, plan === WIDE ? 0.18 : 0.08));
    $("#b-plan").setAttribute("viewBox", `0 0 ${plan.box[0]} ${plan.box[1]}`);
    $("#b-plan").innerHTML = `${defs()}<rect x="0" y="0" width="${plan.box[0]}" height="${plan.box[1]}" fill="url(#la-ground)"/>
      ${roads.map((d) => `<path class="road-soft" d="${d}"/>`).join("")}${roads.map((d, i) => `<path class="road" data-road="${i}" d="${d}"/>`).join("")}
      ${airs.map((d, i) => `<path class="air" data-air="${i}" d="${d}" opacity=".55"/>`).join("")}
      ${plan === WIDE ? depot(HUB[0] - 100, HUB[1] - 40, 140, 70, 2) : depot(HUB[0] - 55, HUB[1] - 26, 110, 52, 2)}<text x="${plan === WIDE ? HUB[0] - 30 : HUB[0]}" y="${HUB[1] + (plan === WIDE ? 52 : 46)}" text-anchor="middle" class="label-muted">Depot</text>
      ${SITES.map(([x, y], i) => `<g class="site" data-site="${i}">${facility(x, y + 8, 1.1)}<text x="${x}" y="${y + 30}" text-anchor="middle">Site ${letter(i)}</text></g>`).join("")}
      <g id="b-movers"></g>`;
    pathEls.length = 0; airEls.length = 0;
    $$<SVGPathElement>("#b-plan [data-road]").forEach((p) => pathEls.push(p));
    $$<SVGPathElement>("#b-plan [data-air]").forEach((p) => airEls.push(p));
  }
  function movers(t: number) {
    const out: string[] = [];
    const k = plan === TALL ? 1.35 : 1.1;
    for (const m of day().moves) {
      if (t < m.start || t > m.end) continue;
      const f = (t - m.start) / Math.max(m.end - m.start, 0.1);
      const site = m.stops[0];
      if (m.kind === "drone") {
        const reach = m.aborted ? 0.55 : 1, out1 = (f < 0.5 ? f * 2 : 2 - f * 2) * reach;
        const p = airEls[site].getPointAtLength(out1 * airEls[site].getTotalLength());
        out.push(droneIcon(p.x, p.y, k, m.aborted && f >= 0.5 ? "aborted" : ""));
      } else {
        // multi-stop van runs visit each site in turn and return
        const legs = m.stops.length * 2, leg = Math.min(legs - 1, Math.floor(f * legs)), lf = f * legs - leg;
        const road = pathEls[m.stops[Math.floor(leg / 2)]], len = road.getTotalLength();
        const p = road.getPointAtLength((leg % 2 === 0 ? lf : 1 - lf) * len);
        out.push(vanIcon(p.x + (m.unit % 2) * 6, p.y - 8 + (m.unit % 2) * 6, k, m.kind === "van" ? "#16333D" : m.fallback ? "#B83A12" : "#47616A"));
      }
    }
    $("#b-movers").innerHTML = out.join("");
  }

  /* gantt */
  function gantt() {
    const lanes: { kind: string; unit: number }[] = [];
    for (const m of day().moves) if (!lanes.some((l) => l.kind === m.kind && l.unit === m.unit)) lanes.push({ kind: m.kind, unit: m.unit });
    const order = ["van", "courier", "drone"];
    lanes.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || a.unit - b.unit);
    const x = (t: number) => ((t - FIRST) / (LAST - FIRST)) * 100;
    const closed = data.states.map((st: number, i: number) => st === 1 ? "" : `<i class="closed" style="left:${x((data.first_hour + i) * 60)}%;width:${100 / 14}%"></i>`).join("");
    const label: Record<string, string> = { van: "Van", courier: "Courier", drone: "Drone" };
    $("#b-gantt").innerHTML = `<div class="gantt"><div class="g-axis" aria-hidden="true"><span></span><span class="g-hours">${Array.from({ length: 15 }, (_, i) => `<i style="left:${x(FIRST + i * 60)}%">${clock(FIRST + i * 60)}</i>`).join("")}</span></div>
      ${lanes.map((l) => `<div class="g-lane"><span class="g-name">${label[l.kind]} <span data-noclaim="id">${l.unit + 1}</span></span><span class="g-track">${l.kind === "drone" ? closed : ""}
        ${day().moves.filter((m: any) => m.kind === l.kind && m.unit === l.unit).map((m: any) => `<button type="button" class="g-bar k-${m.kind}${m.fallback ? " backup" : ""}" data-start="${m.start}" data-end="${m.end}" data-aborted="${m.aborted ? 1 : 0}" data-label="${label[l.kind]} trip from ${clock(m.start)}${m.fallback ? ", backup" : ""}" data-parcel="${m.parcels[0]}" hidden></button>`).join("")}</span></div>`).join("")}
      <div class="g-later" aria-hidden="true"><i id="g-later"></i></div>
      <div class="g-marks" aria-hidden="true"><i class="g-arrive" id="g-arrive"></i><i class="g-deadline" id="g-deadline"></i><i class="g-play" id="g-play"></i></div></div>`;
    $$<HTMLButtonElement>("#b-gantt .g-bar").forEach((b) => b.addEventListener("click", () => pick(Number(b.dataset.parcel))));
  }
  /** Only what has happened by time t: no later trips, no later part of a trip, no outcome in advance. */
  function reveal(t: number) {
    const x = (v: number) => ((v - FIRST) / (LAST - FIRST)) * 100;
    $$<HTMLButtonElement>("#b-gantt .g-bar").forEach((b) => {
      const start = Number(b.dataset.start), end = Number(b.dataset.end), turned = b.dataset.aborted === "1" && t >= (start + end) / 2;
      b.hidden = start > t;
      b.style.left = `${x(start)}%`;
      b.style.width = `${Math.max(0.4, x(Math.min(end, t)) - x(start))}%`;
      b.classList.toggle("aborted", turned);
      b.setAttribute("aria-label", `${b.dataset.label}${t >= end ? ` to ${clock(end)}` : ", under way"}${turned ? ", turned back" : ""}`);
    });
    $("#g-later").style.left = `${x(t)}%`;
  }

  function tokens() {
    $("#b-tokens").innerHTML = day().parcels.map((p: any) => `<li><button type="button" class="tok-btn" data-id="${p.id}" aria-pressed="false"><span class="tok" aria-hidden="true"></span><span class="sr-only"></span></button></li>`).join("");
    $$<HTMLButtonElement>("#b-tokens button").forEach((b) => b.addEventListener("click", () => pick(Number(b.dataset.id))));
  }

  let shownCard = "";
  function card() {
    const p = day().parcels.find((q: any) => q.id === s.picked);
    if (!p) return;
    const t = s.t, booked = t >= p.arrive;
    const all = movesOf(p.id), moves = all.filter((m: any) => m.start <= t);
    const turned = (m: any) => m.aborted && t >= (m.start + m.end) / 2;
    const events = moves.map((m: any) => `<li><span data-noclaim="axis">${clock(m.start)}</span> ${m.kind === "drone" ? (turned(m) ? "Drone flight, turned back" : "Drone flight") : m.fallback ? "Backup courier" : m.kind === "van" ? "Scheduled van" : "Courier trip"} to site ${letter(m.stops[0])}</li>`).join("");
    // the first reason is the choice at booking; later ones belong to later events
    const reasons = p.reason.filter((r: string, k: number) => k === 0 || (r.startsWith("abort") ? all.some(turned) : all.length > 0 && all[all.length - 1].start <= t));
    const outcome = p.delivered !== null && t >= p.delivered ? `Delivered at ${clock(p.delivered)}, ${p.delivered > p.deadline ? "late" : "on time"}.`
      : p.delivered === null && t >= LAST ? "Not delivered by the end of the day." : "Not delivered yet.";
    const html = `<p class="eyebrow">Selected parcel</p><h3>Parcel <span data-noclaim="id">${p.id}</span> to Site ${letter(p.facility)}</h3>
      ${booked ? `<dl><dt>Booked</dt><dd><span data-noclaim="axis">${clock(p.arrive)}</span></dd><dt>Due</dt><dd><span data-noclaim="axis">${clock(p.deadline)}</span>${p.urgent ? " · urgent" : ""}</dd>
      <dt>Why</dt><dd>${reasons.map((r: string) => WHY[r] ?? r).join(" ")}</dd><dt>So far</dt><dd><ol class="events">${events || "<li>No trip yet.</li>"}</ol></dd><dt>Outcome</dt><dd>${outcome}</dd></dl>`
      : `<p class="note">Not booked yet. It arrives later in the day.</p>`}`;
    // rewrite only when something changed, so the live region stays quiet during playback
    if (html !== shownCard) { $("#b-card").innerHTML = html; shownCard = html; }
    const x = (v: number) => `${((v - FIRST) / (LAST - FIRST)) * 100}%`;
    $("#g-arrive").style.left = x(p.arrive); $("#g-deadline").style.left = x(Math.min(p.deadline, LAST));
    $("#g-arrive").hidden = $("#g-deadline").hidden = !booked;
  }

  function totals(t: number) {
    const ps = day().parcels;
    const st = ps.map((p: any) => stateAt(p, t));
    const count = (k: string) => st.filter((x: string) => x === k).length;
    const backups = day().moves.filter((m: any) => m.fallback && m.start <= t).length;
    $("#b-totals").innerHTML = `<p class="eyebrow">So far today</p><dl class="tally" data-noclaim="tally">
      <div><dt>On time</dt><dd>${count("delivered")}</dd></div><div><dt>Late</dt><dd>${count("late")}</dd></div>
      <div><dt>Not delivered</dt><dd>${count("failed")}</dd></div><div><dt>Backup trips</dt><dd>${backups}</dd></div></dl>`;
    $$<HTMLButtonElement>("#b-tokens button").forEach((b, i) => {
      const k = st[i];
      b.className = `tok-btn s-${k}`;
      b.querySelector(".tok")!.textContent = STATE[k][0];
      b.querySelector(".sr-only")!.textContent = `Parcel ${ps[i].id}: ${STATE[k][1]}`;
      b.setAttribute("aria-pressed", String(ps[i].id === s.picked));
      b.setAttribute("data-noclaim", "id");
    });
  }

  const tally = (k: string) => {
    const ps = data.policies[k].parcels;
    const late = ps.filter((p: any) => p.delivered !== null && p.delivered > p.deadline).length;
    const failed = ps.filter((p: any) => p.delivered === null).length;
    return { all: ps.length as number, ontime: ps.length - late - failed, late, failed };
  };
  function compare() {
    const max = Math.max(...Object.keys(PLAN).map((k) => tally(k).all));
    const seg = (cls: string, n: number) => (n ? `<i class="${cls}" data-n="${n}" style="width:${(n / max) * 100}%"></i>` : "");
    $("#b-bars").innerHTML = `<ul class="day-bars" data-noclaim="tally">${Object.keys(PLAN).map((k) => {
      const c = tally(k);
      return `<li data-policy="${k}"${k === s.policy ? ' class="here"' : ""}><span class="db-name">${PLAN[k]}</span>
        <span class="db-track" aria-hidden="true">${seg("ontime", c.ontime)}${seg("late", c.late)}${seg("failed", c.failed)}</span>
        <span class="db-text">${c.ontime} on time · ${c.late} late · ${c.failed} undelivered, of ${c.all}</span></li>`;
    }).join("")}</ul>`;
    const rows = Object.keys(PLAN).map((k) => {
      const d = data.policies[k];
      const flights = d.moves.filter((m: any) => m.kind === "drone").length, back = d.moves.filter((m: any) => m.fallback).length;
      return `<tr${k === s.policy ? ' class="here"' : ""}><th scope="row">${PLAN[k]}</th><td>${flights}</td><td>${back}</td></tr>`;
    }).join("");
    $("#b-compare").innerHTML = `<div class="scroll-x"><table class="data" data-noclaim="tally"><thead><tr><th scope="col">Plan</th><th scope="col">Drone flights</th><th scope="col">Backup trips</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    // report only what the events show about parcels never delivered
    const plan = Object.keys(PLAN).find((k) => tally(k).failed);
    if (!plan) { $("#b-undelivered").textContent = ""; return; }
    const lost = data.policies[plan].parcels.filter((p: any) => p.delivered === null);
    const times: number[] = lost.map((p: any) => p.arrive);
    const noTrip = lost.every((p: any) => !data.policies[plan].moves.some((m: any) => m.parcels.includes(p.id)));
    const noRoad = lost.every((p: any) => p.reason.join() === "no_road_resource");
    const closed = times.every((t) => data.states[Math.floor(t / 60) - data.first_hour] !== 1);
    $("#b-undelivered").innerHTML = `<b>The undelivered parcels (${PLAN[plan].toLowerCase()}).</b> <span data-noclaim="tally">${lost.length}</span> parcels were booked between <span data-noclaim="axis">${clock(Math.min(...times))}</span> and <span data-noclaim="axis">${clock(Math.max(...times))}</span>.${noTrip ? " The record shows no trip for any of them." : ""}${noRoad ? " It gives the reason as no van or courier free before the day ended." : ""}${closed ? " The weather was outside the limits, so no drone could launch." : ""} Observed in this simulated day; the events don't isolate a single cause.`;
  }
  const rule = () => { $("#b-rule").textContent = RULE[s.policy]; };

  function draw() {
    const t = s.t;
    slider.value = String(Math.round(t));
    slider.setAttribute("aria-valuetext", clock(t));
    $("#b-clock").textContent = clock(t);
    const hour = Math.min(Math.max(Math.floor(t / 60) - data.first_hour, 0), data.states.length - 1);
    $("#b-weather").innerHTML = data.states[hour] === 1 ? `<span class="dot open"></span>Weather inside the limits: drones may launch.` : `<span class="dot closed"></span>Weather outside the limits: no drone launches.`;
    $("#g-play").style.left = `${((t - FIRST) / (LAST - FIRST)) * 100}%`;
    movers(t);
    reveal(t);
    totals(t);
    card();
    const p = day().parcels.find((q: any) => q.id === s.picked);
    $$("#b-plan .site").forEach((g, i) => g.classList.toggle("picked", p?.facility === i));
    document.documentElement.dataset.boardTime = String(Math.round(t));
  }

  function pick(id: number) { s.picked = id; draw(); }
  // start on a parcel that already has a story at the clock's time
  const pickDefault = () => {
    const booked = day().parcels.filter((p: any) => p.arrive <= s.t);
    return (booked.find((p: any) => p.reason.includes("abort_weather")) ?? booked.find((p: any) => p.mode === "drone") ?? booked[0] ?? day().parcels[0]).id;
  };

  /* playback */
  const play = $<HTMLButtonElement>("#b-play");
  let last = 0;
  function frame(now: number) {
    if (!s.playing) return;
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    // reduced motion: the clock jumps in 15-minute steps instead of gliding
    if (motionOff()) { if (now - ((frame as any).step ?? 0) > 700) { (frame as any).step = now; s.t = Math.min(LAST, s.t + 15); draw(); } }
    else { s.t = Math.min(LAST, s.t + dt * 10 * s.speed); draw(); }
    if (s.t >= LAST) { stop("Play again"); return; }
    requestAnimationFrame(frame);
  }
  function stop(label = "Play") { s.playing = false; play.textContent = label; play.setAttribute("aria-pressed", "false"); }
  play.addEventListener("click", () => {
    if (s.playing) return stop();
    if (s.t >= LAST) s.t = FIRST;
    s.playing = true; play.textContent = "Pause"; play.setAttribute("aria-pressed", "true");
    last = performance.now(); requestAnimationFrame(frame);
  });
  slider.addEventListener("input", () => { stop(); s.t = Number(slider.value); draw(); });
  $("#b-rewind").addEventListener("click", () => { stop(); s.t = FIRST; draw(); });
  $("#b-back").addEventListener("click", () => { stop(); s.t = Math.max(FIRST, s.t - 15); draw(); });
  $("#b-fwd").addEventListener("click", () => { stop(); s.t = Math.min(LAST, s.t + 15); draw(); });
  $$<HTMLButtonElement>(".speeds button").forEach((b) => b.addEventListener("click", () => { s.speed = Number(b.dataset.speed); $$(".speeds button").forEach((o) => o.setAttribute("aria-pressed", String(o === b))); }));
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });

  planBase(); rule(); gantt(); tokens(); compare();
  new ResizeObserver(() => { const w = $("#b-plan").clientWidth; if (w && (w < 520 ? TALL : WIDE) !== plan) { planBase(); draw(); } }).observe($("#b-plan"));
  s.picked = pickDefault();
  draw();
  (window as any).__board = { s, draw, stateAt, day };
  ready();
}
main();
