import { animate, initShell, motionOff, ready } from "../site/shell.ts";
import { defs, depot, lockIcon, roadPath } from "../site/lineart.ts";
import "./drone.css";

type Part = { name: string; does: string; why: string; study: string; modelled: boolean };
// "In our study" follows config/assumptions.yml: aircraft price, one-off hub cost, yearly fixed cost, cost per flight,
// and how often a flight turns back. Nothing about individual parts was modelled.
const PARTS: Record<string, Part> = {
  shell: { name: "Top cover", does: "Keeps dust, sun and rain off the parts inside.", why: "A damaged or overheated aircraft can't take the next job, so cover wear affects uptime.", study: "Part of the aircraft price. Wear on the cover was not modelled.", modelled: false },
  battery: { name: "Battery pack", does: "Powers the motors and electronics.", why: "It decides how far and how often a drone can fly before charging, which sets daily capacity.", study: "Not modelled: battery life, range and charging time.", modelled: false },
  electronics: { name: "Flight computer", does: "Keeps the aircraft steady and follows its flight plan.", why: "If something fails, the parcel needs another way there. That costs time and money.", study: "Flights that turn back are modelled as a set chance per flight. A courier then takes the parcel.", modelled: true },
  sensors: { name: "Cameras and sensors", does: "Watch the space around the aircraft.", why: "What they can handle affects when flying makes sense at all.", study: "Not modelled as a part. Weather limits are our assumptions, checked against airport records.", modelled: false },
  frame: { name: "Frame and arms", does: "Holds every part in place.", why: "Strength and weight shape what the aircraft can carry, which limits the parcels it can take.", study: "Part of the aircraft price.", modelled: false },
  motors: { name: "Motors", does: "Spin the rotors.", why: "They wear with every flight, which adds to running cost and downtime.", study: "Inside the cost per flight, which counts failed flights too.", modelled: true },
  rotors: { name: "Rotors", does: "Four spinning blades lift the aircraft.", why: "Wind and heat limit them, so they decide how many hours a drone can work.", study: "Not modelled: speed and wind effects. Flight time uses an assumed cruise speed.", modelled: false },
  cargo: { name: "Cargo cradle", does: "Holds one parcel during the flight.", why: "A parcel that doesn't fit goes by road, so the cradle limits which parcels can fly.", study: "Not modelled: payload weight and parcel size.", modelled: false },
  landing: { name: "Landing gear", does: "Supports the aircraft on the ground.", why: "Every landing spot needs space and someone to receive the parcel.", study: "Landing pads sit inside the one-off hub cost.", modelled: true },
};

const $ = <T extends HTMLElement = HTMLElement>(s: string) => document.querySelector(s) as T;
const host = $("#stage");
let viewer: Awaited<ReturnType<typeof import("../site/drone-viewer.ts").mountViewer>> & { stage?: any; isActive?: () => boolean } | null = null;
let loading: Promise<void> | null = null;
let selected: string | null = null;
let amount = 0;

function webgl() {
  try { return !!document.createElement("canvas").getContext("webgl2") && !new URLSearchParams(location.search).has("nowebgl"); } catch { return false; }
}

function detail(id: string | null) {
  const p = id ? PARTS[id] : null;
  $("#detail").innerHTML = p
    ? `<h3>${p.name}</h3><dl><dt>What it does</dt><dd>${p.does}</dd><dt>Why it matters for deliveries</dt><dd>${p.why}</dd>
       <dt>In our study</dt><dd><span class="study ${p.modelled ? "yes" : "no"}">${p.modelled ? "Modelled" : "Not modelled"}</span> ${p.study}</dd></dl>`
    : `<h3>Pick a part</h3><p>Choose a name above, or select a part on the aircraft once the model is open.</p>`;
}

function select(id: string | null) {
  selected = id;
  document.querySelectorAll<HTMLButtonElement>("#parts button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === id)));
  detail(id);
  viewer?.select(id);
  $("#sel-line").classList.remove("drawn");
  requestAnimationFrame(() => $("#sel-line").classList.add("drawn"));
}

function fallback() {
  host.dataset.state = "fallback";
  host.querySelector(".stage-still")!.insertAdjacentHTML("afterend", `<img class="still-exploded" src="${import.meta.env.BASE_URL}assets/renders/drone-exploded-1600.webp" width="1600" height="1200" alt="The concept drone taken apart: top cover, battery pack, flight computer, cameras, frame and arms, motors, rotors, cargo cradle and landing gear.">`);
  $("#activate").hidden = true;
  $("#viewer-controls").innerHTML = `<p class="note">Your browser can't show the 3D model, so these are still images. The part list works the same.</p>`;
  document.documentElement.dataset.viewer = "fallback";
}

async function ensureViewer() {
  if (viewer) return;
  if (!loading) loading = (async () => {
    $("#loading").hidden = false;
    const { mountViewer } = await import("../site/drone-viewer.ts");
    viewer = await mountViewer(host, (id) => select(id === selected ? null : id), (a) => {
      amount = a;
      const slider = $<HTMLInputElement>("#separation");
      slider.value = String(Math.round(a * 100));
      slider.setAttribute("aria-valuetext", a <= 0.001 ? "assembled" : a >= 0.999 ? "fully apart" : `${Math.round(a * 100)} percent apart`);
      $("#assemble").setAttribute("aria-pressed", String(a <= 0.001));
      $("#explode").setAttribute("aria-pressed", String(a >= 0.999));
    });
    host.dataset.state = "model";
    $("#loading").hidden = true;
    $("#zoom").hidden = false;
    viewer.select(selected);
    viewer.stage!.onFrame.push(labels);
    (window as any).__atmos = viewer;
  })();
  await loading;
}

/* labels: every part when taken apart on a wide screen; otherwise one leader line to the chosen part */
const ANCHOR: Record<string, -1 | 1> = { shell: -1, battery: 1, electronics: -1, sensors: 1, frame: -1, motors: -1, rotors: 1, cargo: -1, landing: 1 };
function labels() {
  if (!viewer) return;
  const wide = amount > 0.85 && host.clientWidth >= 700;
  const wires = $("#wires");
  wires.toggleAttribute("hidden", !wide);
  host.classList.toggle("named", wide);
  if (wide) {
    if (!wires.childElementCount) {
      wires.innerHTML = Object.keys(PARTS).map((id) => `<polyline data-for="${id}"/><circle data-for="${id}" r="4"/>`).join("");
      host.querySelector(".overlay")!.insertAdjacentHTML("beforeend", Object.entries(PARTS).map(([id, p]) => `<button type="button" class="callout" data-id="${id}" tabindex="-1" aria-hidden="true">${p.name}</button>`).join(""));
      host.querySelectorAll<HTMLButtonElement>(".callout").forEach((b) => b.addEventListener("click", () => select(selected === b.dataset.id ? null : b.dataset.id!)));
    }
    for (const side of [-1, 1] as const) {
      let floor = 20;
      const items = Object.keys(PARTS).filter((id) => ANCHOR[id] === side).map((id) => ({ id, p: viewer!.screenOf(id) })).sort((a, b) => a.p.y - b.p.y);
      for (const it of items) {
        const b = host.querySelector<HTMLElement>(`.callout[data-id="${it.id}"]`)!;
        const y = Math.min(Math.max(it.p.y, floor), host.clientHeight - 120);
        floor = y + 50;
        const edge = side < 0 ? 14 + b.offsetWidth : host.clientWidth - 14 - b.offsetWidth;
        b.style.left = `${side < 0 ? 14 : edge}px`;
        b.style.top = `${y - 21}px`;
        b.setAttribute("aria-pressed", String(selected === it.id));
        wires.querySelector(`polyline[data-for="${it.id}"]`)!.setAttribute("points", `${edge},${y} ${edge - side * 18},${y} ${it.p.x},${it.p.y}`);
        const c = wires.querySelector(`circle[data-for="${it.id}"]`)!;
        c.setAttribute("cx", String(it.p.x)); c.setAttribute("cy", String(it.p.y));
      }
    }
  }
  const tag = $("#tag"), line = $("#sel-line").querySelector("polyline")!;
  const show = !!selected && !wide;
  tag.hidden = !show;
  $("#sel-line").toggleAttribute("hidden", !show);
  if (!show) return;
  const p = viewer.screenOf(selected!);
  tag.textContent = PARTS[selected!].name;
  const left = p.x > host.clientWidth / 2;
  const tx = Math.min(Math.max(p.x + (left ? -90 : 90), tag.offsetWidth / 2 + 12), host.clientWidth - tag.offsetWidth / 2 - 12);
  const ty = Math.max(p.y - 90, host.clientWidth < 600 ? 84 : 40);
  tag.style.left = `${tx}px`; tag.style.top = `${ty}px`;
  line.setAttribute("points", `${p.x},${p.y} ${tx},${ty + 18}`);
}

function initViewerUI() {
  if (!webgl()) { fallback(); return; }
  const go = async (fn: () => void | Promise<void>) => { await ensureViewer(); await fn(); };
  const activate = async (on: boolean) => {
    await ensureViewer();
    viewer!.setActive(on);
    host.dataset.active = String(on);
    $("#activate").hidden = on;
    $("#exit").hidden = !on;
    $("#hint").hidden = !on;
    if (on) host.querySelector("canvas")?.focus({ preventScroll: true });
  };
  $("#activate").addEventListener("click", () => activate(true));
  $("#exit").addEventListener("click", () => { activate(false); $("#activate").focus({ preventScroll: true }); });
  addEventListener("keydown", (e) => { if (e.key === "Escape" && host.dataset.active === "true") { activate(false); $("#activate").focus({ preventScroll: true }); } });
  $("#explode").addEventListener("click", () => go(() => viewer!.explode(1)));
  $("#assemble").addEventListener("click", () => go(() => viewer!.explode(0)));
  $<HTMLInputElement>("#separation").addEventListener("input", (e) => go(() => viewer!.setAmount(Number((e.target as HTMLInputElement).value) / 100)));
  document.querySelectorAll<HTMLButtonElement>("[data-view]").forEach((b) => b.addEventListener("click", () => go(() => viewer!.view(b.dataset.view!))));
  $("#reset").addEventListener("click", () => go(() => { select(null); viewer!.reset(); }));
  $("#zoom-in").addEventListener("click", () => viewer?.zoomBy(0.82));
  $("#zoom-out").addEventListener("click", () => viewer?.zoomBy(1.22));
}

/* ---------- the service stepper ---------- */
const STEPS = [
  ["The aircraft", "It is the part everyone pictures. In our study, its price is one cost among several."],
  ["Hub and charging", "A drone needs a base: a landing pad, chargers and a secure room. In our study this is a one-off hub cost."],
  ["People", "Someone plans flights, loads parcels and keeps watch. In our study, people sit inside one yearly fixed cost."],
  ["Maintenance and insurance", "Parts wear out and the fleet must be insured. In our study these sit inside the yearly fixed cost and the cost per flight."],
  ["Permission: Unknown", "Flights need permission to operate. Whether these flights would be allowed today is unknown, and the study does not assume it."],
  ["The backup van", "Every drone plan in this study keeps the same vans and couriers on the road. When a flight turns back, a courier takes the parcel."],
];
function serviceScene() {
  const R = `${import.meta.env.BASE_URL}assets/renders/`;
  const person = (x: number) => `<g transform="translate(${x} 0)"><circle cx="0" cy="-34" r="7" class="bld"/><path class="bld" d="M-10 0 v-14 a10 10 0 0 1 20 0 v14z"/></g>`;
  return `<svg class="la svc-svg" viewBox="0 0 720 420">${defs()}
    <rect class="ground" x="0" y="300" width="720" height="120"/><line class="horizon" x1="0" x2="720" y1="300" y2="300"/>
    <g class="svc s1">${depot(380, 196, 230, 104, 3)}<g transform="translate(330 300)"><rect x="-18" y="-34" width="14" height="34" rx="3" class="bld"/><rect x="-14" y="-28" width="6" height="8" fill="#1756D1"/></g></g>
    <g class="svc s2"><g transform="translate(440 300)">${person(0)}${person(26)}${person(52)}</g></g>
    <g class="svc s3"><g transform="translate(640 228)"><circle r="22" class="bld"/><path d="M-8 6 l12 -12 a6 6 0 1 1 4 4 l-12 12z" class="stroke"/></g><g transform="translate(640 168)"><path class="bld" d="M0 -22 l18 7 v11 c0 12 -9 20 -18 24 c-9 -4 -18 -12 -18 -24 v-11z"/><path class="stroke" d="M-7 0 l5 5 l9 -10"/></g></g>
    <g class="svc s4"><g transform="translate(560 96)"><rect x="-78" y="-26" width="156" height="52" rx="26" fill="#fff" stroke="#16333D" stroke-width="1.4"/>${lockIcon(-50, -4, 1.2)}<text x="-26" y="5">Permission:</text><text x="-26" y="21" class="label-muted">Unknown</text></g></g>
    <path class="air svc s0" d="M120 150 Q 260 40 420 120"/>
    <path class="road svc s5" d="${roadPath(0, 380, 720, 372, 0.4)}"/>
    <g class="svc s5 svc-van"><image href="${R}van-side-800.webp" x="40" y="250" width="240" height="135" preserveAspectRatio="xMidYMax meet"/></g>
    <g class="svc-drone"><image href="${R}drone-34-left-800.webp" x="0" y="0" width="400" height="300" preserveAspectRatio="xMidYMid meet"/></g></svg>`;
}
function initStepper() {
  let step = 0;
  $("#svc-scene").innerHTML = serviceScene();
  const dots = $("#svc-dots");
  dots.innerHTML = STEPS.map((s, i) => `<li><button type="button" data-step="${i}" aria-label="Step ${i + 1}: ${s[0]}"></button></li>`).join("");
  const drone = document.querySelector(".svc-drone")!;
  function show(next: number) {
    const prev = step;
    step = next;
    const [title, body] = STEPS[step];
    $("#svc-copy").innerHTML = `<h3>${step === 4 ? `<svg class="lock" viewBox="-10 -10 20 22" width="20" height="22" aria-hidden="true">${lockIcon(0, 0, 1)}</svg> ` : ""}${title}</h3><p>${body}</p>`;
    $("#svc-count").textContent = `Step ${step + 1} of ${STEPS.length}`;
    $<HTMLButtonElement>("#svc-back").disabled = step === 0;
    $("#svc-next").textContent = step === STEPS.length - 1 ? "Start again" : "Next";
    dots.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-current", String(i === step)));
    document.querySelectorAll<SVGGElement>(".svc").forEach((g) => {
      const k = Number([...g.classList].find((c) => /^s\d$/.test(c))!.slice(1));
      g.classList.toggle("on", k <= step);
    });
    const big = step === 0;
    const from = prev === 0 ? "translate(140px, 40px) scale(1)" : "translate(40px, 30px) scale(0.48)";
    const to = big ? "translate(140px, 40px) scale(1)" : "translate(40px, 30px) scale(0.48)";
    if (from !== to) animate(drone, [{ transform: from }, { transform: to }], motionOff() ? 0 : 700, "cubic-bezier(.16,1,.3,1)");
    else (drone as HTMLElement).style.transform = to;
  }
  $("#svc-next").addEventListener("click", () => show(step === STEPS.length - 1 ? 0 : step + 1));
  $("#svc-back").addEventListener("click", () => show(Math.max(0, step - 1)));
  dots.querySelectorAll<HTMLButtonElement>("button").forEach((b) => b.addEventListener("click", () => show(Number(b.dataset.step))));
  show(0);
  (window as any).__stepper = { show, step: () => step };
}

initShell();
document.querySelectorAll<HTMLButtonElement>("#parts button").forEach((b) => b.addEventListener("click", () => select(selected === b.dataset.id ? null : b.dataset.id!)));
initViewerUI();
initStepper();
ready();
