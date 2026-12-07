import { $, $$, badge, load, reducedMotion, segmented } from "./dom.ts";
import { POLICY } from "./fleet.ts";
import { ARCH, STATION_NAME } from "./state.ts";

const FIRST = 7 * 60, LAST = 21 * 60;
const HUB: [number, number] = [200, 170];
const clock = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(Math.floor(m % 60)).padStart(2, "0")}`;
const letter = (i: number) => "ABCDEFGH"[i];
const spot = (i: number, n: number): [number, number] => {
  const a = (i / n) * Math.PI * 2 - Math.PI / 2 + Math.PI / n;
  return [HUB[0] + Math.cos(a) * 150, HUB[1] + Math.sin(a) * 135];
};

const WHY: Record<string, string> = {
  batch_on_time: "The next scheduled van could arrive in time, so it went on the van.",
  courier_batch_too_slow: "The next van would have been late, so a dedicated courier took it.",
  late_earliest_arrival: "Nothing could meet the deadline, so it took whichever would arrive soonest.",
  no_road_resource: "No van or courier could take it before the day ended.",
  drone_first: "This rule sends a parcel by drone whenever a drone can make the deadline.",
  drone_urgent_batch_too_slow: "It was urgent and the van would be late, so a drone was chosen.",
  cheapest_batch: "Of the options that could arrive in time, the van had the lowest expected cost.",
  cheapest_dedicated: "Of the options that could arrive in time, a courier had the lowest expected cost.",
  cheapest_drone: "Of the options that could arrive in time, a drone had the lowest expected cost.",
  gate_closed_at_launch: "When the drone was due to launch, the weather test failed, so the choice was made again.",
  abort_weather: "The weather closed during the flight. The drone turned back and a courier finished the job.",
  abort_other: "The flight failed for a non-weather reason and a courier finished the job.",
};
const MODE: Record<string, string> = { batch: "Scheduled van", dedicated: "Courier", drone: "Drone", fallback: "Drone, then courier", failed: "Not delivered" };

/** Position along a polyline, t in [0, 1]. */
function along(points: [number, number][], t: number): [number, number] {
  const lengths = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
  let left = Math.max(0, Math.min(1, t)) * lengths.reduce((a, b) => a + b, 0);
  for (let i = 0; i < lengths.length; i++) {
    if (left <= lengths[i] && lengths[i] > 0) {
      const f = left / lengths[i];
      return [points[i][0] + (points[i + 1][0] - points[i][0]) * f, points[i][1] + (points[i + 1][1] - points[i][1]) * f];
    }
    left -= lengths[i];
  }
  return points[points.length - 1];
}

const VAN = (x: number, y: number, fill: string) => `<g transform="translate(${x} ${y})"><path d="M-12 -7h15l8 7v6h-23z" fill="${fill}" stroke="#fff"/><circle cx="-6" cy="7" r="3" fill="#29204d"/><circle cx="6" cy="7" r="3" fill="#29204d"/></g>`;
const UAV = (x: number, y: number) => `<g transform="translate(${x} ${y})" stroke="#7450e8" stroke-width="2" fill="#fff"><path d="M-8 -8L8 8M-8 8L8 -8"/><circle cx="-8" cy="-8" r="4"/><circle cx="8" cy="-8" r="4"/><circle cx="-8" cy="8" r="4"/><circle cx="8" cy="8" r="4"/><rect x="-4" y="-4" width="8" height="8" fill="#7450e8"/></g>`;

export async function initReplay() {
  const data = await load("replay.json");
  const state = { policy: "P2", time: 9 * 60, picked: 1, playing: false };
  const points: [number, number][] = Array.from({ length: data.facilities }, (_, i) => spot(i, data.facilities));
  const root = $("#replay-tool");
  root.innerHTML = `<div id="r-policy"></div>
    <div class="replay">
      <div class="panel">
        <div class="panel-head">${badge("simulated")}<span class="note">${ARCH[data.archetype]} · <span data-noclaim="id">${data.drones}</span> drones · weather of <span data-noclaim="id">${data.date}</span>, ${STATION_NAME[data.station]}</span></div>
        <div class="transport"><span class="clock" id="r-clock" data-noclaim="axis"></span><button type="button" class="button small" id="r-play">Play the day</button></div>
        <input type="range" id="r-time" min="${FIRST}" max="${LAST}" step="5" aria-label="Time of day" style="width:100%;height:44px;accent-color:var(--violet)">
        <div class="hours" role="img" aria-label="Weather test by hour. Hatched hours failed." style="grid-template-columns:repeat(14,1fr)">${data.states.map((s: number, i: number) => `<span class="${s === 1 ? "" : "closed"}" title="${clock((data.first_hour + i) * 60)} ${s === 1 ? "open" : "closed"}"></span>`).join("")}</div>
        <div class="hour-labels" aria-hidden="true" data-noclaim="axis">${data.states.map((_: number, i: number) => `<span>${String(data.first_hour + i).padStart(2, "0")}</span>`).join("")}</div>
        <p class="note" id="r-weather" aria-live="polite"></p>
        <svg viewBox="0 0 400 340" id="r-map" role="img" aria-label="Schematic of a hub and eight facilities with vans, couriers and drones moving between them. Not a real map." data-noclaim="axis" style="display:block;width:100%;height:auto"></svg>
        <ul class="legend"><li><span class="swatch" style="background:var(--ink)"></span>Van</li><li><span class="swatch" style="background:var(--teal)"></span>Courier</li><li><span class="swatch" style="background:var(--violet)"></span>Drone</li></ul>
        <p class="note">An abstract diagram. Positions are not places, and movement between them is illustrative.</p>
      </div>
      <div class="panel"><div class="story" id="r-story" aria-live="polite"></div><h3>The day's parcels</h3><ul class="parcel-list" id="r-list"></ul></div>
    </div>`;

  segmented($("#r-policy"), "Dispatch rule", [{ value: "P0", html: "Road only" }, ...Object.entries(POLICY).map(([value, html]) => ({ value, html }))], state.policy, (v) => { state.policy = v; list(); draw(); });
  const slider = $<HTMLInputElement>("#r-time");
  const day = () => data.policies[state.policy];

  function draw() {
    const t = state.time;
    slider.value = String(Math.round(t));
    slider.setAttribute("aria-valuetext", clock(t));
    $("#r-clock").textContent = clock(t);
    const hour = Math.min(Math.floor(t / 60), data.first_hour + data.states.length - 1) - data.first_hour;
    $("#r-weather").textContent = data.states[hour] === 1 ? "Weather test: open. Drones may launch." : "Weather test: closed. No drone launches.";
    $$("#replay-tool .hours span").forEach((s, i) => s.classList.toggle("now", i === hour));
    const picked = day().parcels.find((p: any) => p.id === state.picked);
    const lines = points.map(([x, y]) => `<line x1="${HUB[0]}" y1="${HUB[1]}" x2="${x}" y2="${y}" stroke="#ddd6fe" stroke-width="2"/>`).join("");
    const nodes = points.map(([x, y], i) => {
      const on = picked?.facility === i;
      return `<circle cx="${x}" cy="${y}" r="${on ? 18 : 14}" fill="${on ? "#29204d" : "#fff"}" stroke="#29204d" stroke-width="2"/><text x="${x}" y="${y + 5}" text-anchor="middle" font-size="14" font-family="IBM Plex Mono" fill="${on ? "#fff" : "#29204d"}">${letter(i)}</text>`;
    }).join("");
    const moving = day().moves.filter((m: any) => t >= m.start && t <= m.end).map((m: any) => {
      const f = (t - m.start) / Math.max(m.end - m.start, 0.1);
      if (m.kind === "drone") {
        const target = points[m.stops[0]];
        const reach = m.aborted ? 0.55 : 1;
        const out = (f < 0.5 ? f * 2 : 2 - f * 2) * reach;
        const [x, y] = along([HUB, target], out * 0.84);
        return UAV(x, y - Math.sin(out * Math.PI) * 22);
      }
      const near = ([x, y]: [number, number]): [number, number] => [HUB[0] + (x - HUB[0]) * 0.84, HUB[1] + (y - HUB[1]) * 0.84];
      const [x, y] = along([HUB, ...m.stops.map((s: number) => near(points[s])), HUB], f);
      return VAN(x + (m.unit % 3) * 3, y + (m.unit % 3) * 3, m.kind === "van" ? "#29204d" : "#0e6e7e");
    }).join("");
    $("#r-map").innerHTML = `${lines}<rect x="${HUB[0] - 22}" y="${HUB[1] - 18}" width="44" height="36" rx="6" fill="#29204d"/><text x="${HUB[0]}" y="${HUB[1] + 5}" text-anchor="middle" font-size="12" font-family="IBM Plex Mono" fill="#fff">HUB</text>${nodes}${moving}`;
    $$("#r-list button").forEach((b) => b.classList.toggle("future", Number(b.dataset.arrive) > t));
  }

  function story() {
    const p = day().parcels.find((q: any) => q.id === state.picked);
    const late = p.delivered === null || p.delivered > p.deadline;
    $("#r-story").innerHTML = `<p class="takeaway-line">Parcel <span data-noclaim="id">${p.id}</span> to facility ${letter(p.facility)}: ${p.urgent ? "urgent" : "standard"}, by ${MODE[p.mode].toLowerCase()}.</p>
      <p>Requested ${clock(p.arrive)}, due ${clock(p.deadline)}. ${p.delivered === null ? "It was not delivered." : `Delivered ${clock(p.delivered)}, ${late ? "late" : "on time"}.`}</p>
      <p style="margin:0">${p.reason.map((r: string) => WHY[r] ?? r).join(" ")}</p>`;
  }

  function list() {
    $("#r-list").innerHTML = day().parcels.map((p: any) => {
      const late = p.delivered === null || p.delivered > p.deadline;
      return `<li><button type="button" data-id="${p.id}" data-arrive="${p.arrive}" aria-pressed="${p.id === state.picked}"><span data-noclaim="axis">${clock(p.arrive)}</span><span>Facility ${letter(p.facility)}${p.urgent ? " · urgent" : ""} · ${MODE[p.mode]}</span><span>${late ? "✕ late" : "✓"}</span></button></li>`;
    }).join("");
    $$("#r-list button").forEach((b) => b.addEventListener("click", () => {
      state.picked = Number(b.dataset.id);
      state.time = Math.max(FIRST, Number(b.dataset.arrive));
      $$("#r-list button").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
      story(); draw();
    }));
    story();
  }

  const play = $<HTMLButtonElement>("#r-play");
  let last = 0;
  const frame = (now: number) => {
    if (!state.playing) return;
    const dt = (now - last) / 1000;
    // with reduced motion the clock moves in half-hour steps instead of gliding
    if (reducedMotion()) { if (dt >= 1) { state.time += 30; last = now; draw(); } }
    else { state.time += dt * 18; last = now; draw(); }
    if (state.time >= LAST) { state.time = LAST; draw(); stop("Play the day again"); return; }
    requestAnimationFrame(frame);
  };
  const stop = (label = "Play") => { state.playing = false; play.textContent = label; };
  play.addEventListener("click", () => {
    if (state.playing) return stop();
    if (state.time >= LAST) state.time = FIRST;
    state.playing = true;
    play.textContent = "Pause";
    last = performance.now();
    requestAnimationFrame(frame);
  });
  slider.addEventListener("input", () => { stop(); state.time = Number(slider.value); draw(); });

  // start on a parcel whose story shows the trade-off: one that did not simply ride the van
  state.picked = (day().parcels.find((p: any) => p.reason.includes("abort_weather")) ?? day().parcels[0]).id;
  state.time = day().parcels.find((p: any) => p.id === state.picked).arrive + 5;
  list(); draw();
}
