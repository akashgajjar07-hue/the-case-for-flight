// "Inside the Drone": a concept aircraft you can orbit, take apart and inspect. No specifications are implied.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { base, blob, createStage, lightRig, loadModel, project, webglAvailable } from "./three-stage.ts";

export const PARTS = [
  { id: "shell", name: "Top cover", does: "Keeps dust, rain and sun off the parts inside.", why: "A damaged or hot aircraft cannot take the next job.", modelled: false },
  { id: "battery", name: "Battery pack", does: "Powers the motors and the electronics.", why: "It limits how far and how often a drone can fly.", modelled: false },
  { id: "electronics", name: "Flight computer", does: "Keeps the aircraft steady and follows its instructions.", why: "If it fails, the parcel needs another way there.", modelled: false },
  { id: "sensors", name: "Cameras and sensors", does: "Look at what is around the aircraft.", why: "What they can see affects when flying makes sense.", modelled: false },
  { id: "frame", name: "Frame and arms", does: "Holds every part in place.", why: "Strength and weight shape what can be carried.", modelled: false },
  { id: "motors", name: "Motors", does: "Turn the rotors.", why: "Wear adds to the cost of keeping a fleet ready.", modelled: false },
  { id: "rotors", name: "Rotors", does: "Four spinning blades create lift.", why: "Wind affects them. The study assumes wind limits.", modelled: false },
  { id: "cargo", name: "Cargo cradle", does: "Holds the parcel during the trip.", why: "A parcel that does not fit goes by road.", modelled: false },
  { id: "landing", name: "Landing gear", does: "Supports the aircraft on the ground.", why: "Every landing place needs space and a person's care.", modelled: false },
];
// The study does not model any aircraft part. It models yearly cost, cost per attempt, travel time and weather limits.
const MODELLED_NOTE: Record<string, string> = {
  battery: "Not modelled. The study has no battery, range or payload limits.",
  rotors: "Not modelled as a part. Wind limits are our assumption.",
  cargo: "Not modelled. The study has no payload or parcel size limit.",
};

const $ = <T extends HTMLElement = HTMLElement>(s: string) => document.querySelector(s) as T;

function detail(id: string | null) {
  const part = PARTS.find((p) => p.id === id);
  $("#detail").innerHTML = part
    ? `<h2>${part.name}</h2><dl><dt>What it does</dt><dd>${part.does}</dd><dt>Why it matters for deliveries</dt><dd>${part.why}</dd>
       <dt>Did our study model it?</dt><dd><span class="chip">${MODELLED_NOTE[part.id] ? "No" : "No, not as a part"}</span> ${MODELLED_NOTE[part.id] ?? "We model the cost of an attempt and of owning a drone, not its parts."}</dd></dl>`
    : `<h2>Pick a part</h2><p>Choose a name above, or select the part on the aircraft.</p><p class="note">This is a concept drawing, not a real or tested aircraft.</p>`;
}

async function main() {
  const host = $("#stage");
  $("#parts").innerHTML = PARTS.map((p) => `<li><button type="button" data-id="${p.id}" aria-pressed="false">${p.name}</button></li>`).join("");
  let selected: string | null = null;
  const buttons = [...document.querySelectorAll<HTMLButtonElement>("#parts button")];
  let select = (id: string | null) => {
    selected = id;
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === id)));
    detail(id);
  };
  detail(null);
  buttons.forEach((b) => b.addEventListener("click", () => select(selected === b.dataset.id ? null : b.dataset.id!)));

  if (!webglAvailable()) {
    host.classList.add("fallback");
    host.style.height = "auto";
    host.innerHTML = `<img src="${base}atmos/art/drone-assembled.webp" width="1600" height="1200" alt="Still image of the concept aircraft, assembled.">
      <img src="${base}atmos/art/drone-exploded.webp" width="1600" height="1200" alt="Still image of the concept aircraft taken apart: cover, battery, flight computer, frame, motors, rotors, cameras, cradle and landing gear.">`;
    $("#controls").innerHTML = `<p class="note">Your browser cannot show the 3D model, so these are still images. The part list works the same.</p>`;
    document.documentElement.dataset.ready = "true";
    return;
  }

  const stage = createStage(host, 28);
  lightRig(stage, -0.71, 3.5);
  const shadow = blob(1.5, 0.28);
  shadow.position.y = -0.705;
  stage.scene.add(shadow);
  const model = await loadModel("drone");
  stage.scene.add(model);

  const groups = new Map<string, THREE.Object3D>();
  model.traverse((o) => { if (o.userData.explode_offset) groups.set(o.userData.semantic_id, o); });
  const origin = new Map([...groups].map(([id, g]) => [id, g.position.clone()]));
  const offset = new Map([...groups].map(([id, g]) => [id, new THREE.Vector3().fromArray(g.userData.explode_offset)]));
  const partOf = (o: THREE.Object3D | null): string | null => (!o ? null : o.userData.semantic_id ?? partOf(o.parent));
  // each part gets its own materials so highlighting one cannot tint another
  const materials = new Map<string, THREE.MeshStandardMaterial[]>();
  model.traverse((o) => {
    const mesh = o as THREE.Mesh;
    const id = partOf(o);
    if (!mesh.isMesh || !id) return;
    const own = (mesh.material as THREE.MeshStandardMaterial).clone();
    own.userData.emissive = own.emissive.clone();
    own.userData.intensity = own.emissiveIntensity;
    mesh.material = own;
    materials.set(id, [...(materials.get(id) ?? []), own]);
  });

  // ---- camera framing: the whole aircraft always fits, whatever the shape of the screen ----
  const controls = new OrbitControls(stage.camera, stage.renderer.domElement);
  controls.enablePan = false;
  controls.enableDamping = false;
  controls.minPolarAngle = 0.05;
  controls.maxPolarAngle = Math.PI * 0.62;
  let amount = 0, zoom = 1;
  const VIEWS: Record<string, [number, number]> = { three: [-32, 20], front: [0, 7], top: [0, 86] };
  let [azimuth, elevation] = VIEWS.three;
  const fitDistance = () => {
    const half = THREE.MathUtils.degToRad(stage.camera.fov / 2);
    const halfW = Math.atan(Math.tan(half) * stage.camera.aspect);
    const width = 1.62 + 0.05 * amount, height = 0.72 + 1.14 * amount;
    return Math.max(width / Math.tan(halfW), height / Math.tan(half)) + 0.9;
  };
  const target = () => new THREE.Vector3(0, -0.12 - 0.12 * amount, 0);
  function place() {
    const d = fitDistance() * zoom, a = THREE.MathUtils.degToRad(azimuth), e = THREE.MathUtils.degToRad(elevation);
    controls.target.copy(target());
    stage.camera.position.set(Math.sin(a) * Math.cos(e) * d, Math.sin(e) * d, Math.cos(a) * Math.cos(e) * d).add(controls.target);
    stage.camera.lookAt(controls.target);
    controls.minDistance = fitDistance() * 0.45;
    controls.maxDistance = fitDistance() * 1.8;
    stage.invalidate();
  }
  const readBack = () => {
    const v = stage.camera.position.clone().sub(controls.target);
    azimuth = THREE.MathUtils.radToDeg(Math.atan2(v.x, v.z));
    elevation = THREE.MathUtils.radToDeg(Math.asin(v.y / v.length()));
    zoom = v.length() / fitDistance();
  };
  controls.addEventListener("change", () => { readBack(); stage.invalidate(); });
  host.addEventListener("stage-resize", place);

  // ---- explode and assemble from the stored transforms, so repeated toggles cannot drift ----
  const slider = $<HTMLInputElement>("#separation");
  function setAmount(a: number) {
    amount = a;
    for (const [id, g] of groups) g.position.copy(origin.get(id)!).addScaledVector(offset.get(id)!, a);
    stage.scene.children.forEach((c) => { if (c !== model && (c as THREE.Mesh).isMesh) c.position.y = (c === shadow ? -0.705 : -0.71) - 1.0 * a; });
    slider.value = String(Math.round(a * 100));
    slider.setAttribute("aria-valuetext", a === 0 ? "assembled" : a === 1 ? "fully apart" : `${Math.round(a * 100)} percent apart`);
    $("#assemble").setAttribute("aria-pressed", String(a === 0));
    $("#explode").setAttribute("aria-pressed", String(a === 1));
    place();
  }
  const move = (to: number) => { stage.cancelTweens(); const from = amount; return stage.tween(0.95, (t) => setAmount(t === 1 ? to : from + (to - from) * t)); };
  $("#explode").addEventListener("click", () => move(1));
  $("#assemble").addEventListener("click", () => move(0));
  slider.addEventListener("input", () => { stage.cancelTweens(); setAmount(Number(slider.value) / 100); });

  function view(name: string) {
    const [a, e] = VIEWS[name], fromA = azimuth, fromE = elevation, fromZ = zoom;
    const turn = ((a - fromA + 540) % 360) - 180;
    return stage.tween(0.6, (t) => { azimuth = fromA + turn * t; elevation = fromE + (e - fromE) * t; zoom = fromZ + (1 - fromZ) * t; place(); });
  }
  document.querySelectorAll<HTMLButtonElement>("[data-view]").forEach((b) => b.addEventListener("click", () => view(b.dataset.view!)));
  $("#reset").addEventListener("click", () => { select(null); move(0); view("three"); });
  const zoomBy = (f: number) => { zoom = THREE.MathUtils.clamp(zoom * f, 0.45, 1.8); place(); };
  $("#zoom-in").addEventListener("click", () => zoomBy(0.82));
  $("#zoom-out").addEventListener("click", () => zoomBy(1.22));

  // ---- deliberate activation: the page scrolls normally until the visitor asks to explore ----
  const canvas = stage.renderer.domElement;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "3D concept aircraft. Arrow keys turn it, plus and minus zoom.");
  canvas.tabIndex = 0;
  let active = false;
  function setActive(on: boolean) {
    active = on;
    controls.enabled = on;
    canvas.style.touchAction = on ? "none" : "pan-y";
    host.classList.toggle("active", on);
    $("#activate").hidden = on;
    $("#exit").hidden = !on;
    $("#hint").hidden = !on;
  }
  $("#activate").addEventListener("click", () => { setActive(true); canvas.focus({ preventScroll: true }); });
  $("#exit").addEventListener("click", () => { setActive(false); $("#activate").focus({ preventScroll: true }); });
  addEventListener("keydown", (e) => { if (e.key === "Escape" && active) setActive(false); });
  // without Ctrl or Command the wheel never reaches the orbit controls, so the page keeps scrolling
  host.addEventListener("wheel", (e) => { if (!(e.ctrlKey || e.metaKey)) e.stopPropagation(); else if (!active) { e.preventDefault(); e.stopPropagation(); zoomBy(e.deltaY > 0 ? 1.08 : 0.93); } }, { capture: true, passive: false });
  canvas.addEventListener("keydown", (e) => {
    const steps: Record<string, () => void> = {
      ArrowLeft: () => (azimuth -= 12), ArrowRight: () => (azimuth += 12),
      ArrowUp: () => (elevation = Math.min(86, elevation + 8)), ArrowDown: () => (elevation = Math.max(-18, elevation - 8)),
      "+": () => zoomBy(0.82), "=": () => zoomBy(0.82), "-": () => zoomBy(1.22),
    };
    if (!steps[e.key]) return;
    e.preventDefault();
    steps[e.key]();
    place();
  });

  // ---- selection: a click or tap that did not drag ----
  const ray = new THREE.Raycaster();
  let down: [number, number] | null = null;
  canvas.addEventListener("pointerdown", (e) => (down = [e.clientX, e.clientY]));
  canvas.addEventListener("pointerup", (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) return;
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), stage.camera);
    select(partOf(ray.intersectObject(model, true)[0]?.object ?? null));
  });

  const tag = $("#tag");
  const listSelect = select;
  select = (id) => {
    listSelect(id);
    for (const [part, list] of materials) for (const m of list) {
      const on = part === id;
      m.emissive.copy(on ? new THREE.Color(0x1756d1) : m.userData.emissive);
      m.emissiveIntensity = on ? Math.max(0.55, m.userData.intensity) : m.userData.intensity;
      m.transparent = !!id && !on;
      m.opacity = id && !on ? 0.38 : 1;
      m.needsUpdate = true;
    }
    stage.invalidate();
  };
  stage.onFrame.push(() => {
    const g = selected ? groups.get(selected) : null;
    tag.hidden = !g || named();
    if (!g || named()) return;
    model.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(g);
    const point = box.getCenter(new THREE.Vector3());
    point.y = box.max.y;
    const p = project(stage, host, point);
    tag.textContent = PARTS.find((x) => x.id === selected)!.name;
    tag.style.left = `${Math.min(Math.max(p.x, 70), host.clientWidth - 70)}px`;
    tag.style.top = `${Math.max(p.y, 52)}px`;
  });

  // ---- taken apart on a wide screen: name every part, with a leader line to it ----
  // anchor = a point on the part in model space (null = its centre); side keeps central parts from swapping columns
  const ANCHORS: Record<string, { at: [number, number, number] | null; side?: -1 | 1 }> = {
    shell: { at: null, side: -1 }, battery: { at: null, side: 1 }, electronics: { at: null, side: -1 }, sensors: { at: null, side: 1 },
    frame: { at: [-0.62, 0.0, 0.46] }, motors: { at: [-0.99, 0.13, 0.74] }, rotors: { at: [0.99, 0.26, 0.74] },
    cargo: { at: null, side: -1 }, landing: { at: [0.4, -0.66, 0.2], side: 1 },
  };
  const wires = $("#wires");
  const callouts = PARTS.map((p) => {
    const line = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot.setAttribute("r", "4");
    wires.append(line, dot);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "callout";
    button.tabIndex = -1; // the part list is the keyboard route
    button.setAttribute("aria-hidden", "true");
    button.textContent = p.name;
    button.addEventListener("click", () => select(selected === p.id ? null : p.id));
    host.querySelector(".overlay")!.append(button);
    return { id: p.id, line, dot, button };
  });
  const named = () => amount > 0.85 && host.clientWidth >= 700;
  stage.onFrame.push(() => {
    const show = named();
    wires.toggleAttribute("hidden", !show);
    callouts.forEach((c) => (c.button.hidden = !show));
    if (!show) return;
    model.updateMatrixWorld(true);
    const items = callouts.map((c) => {
      const g = groups.get(c.id)!, a = ANCHORS[c.id];
      const world = a.at ? new THREE.Vector3(...a.at).add(g.position) : new THREE.Box3().setFromObject(g).getCenter(new THREE.Vector3());
      const p = project(stage, host, world);
      return { ...c, p, side: a.side ?? (p.x < host.clientWidth / 2 ? -1 : 1) };
    });
    for (const side of [-1, 1]) {
      let floor = 24;
      for (const it of items.filter((i) => i.side === side).sort((x, y) => x.p.y - y.p.y)) {
        const y = Math.min(Math.max(it.p.y, floor), host.clientHeight - 130);
        floor = y + 52;
        const w = it.button.offsetWidth;
        const edge = side < 0 ? 14 + w : host.clientWidth - 14 - w;
        it.button.style.left = `${side < 0 ? 14 : edge}px`;
        it.button.style.top = `${y - 22}px`;
        it.button.setAttribute("aria-pressed", String(selected === it.id));
        it.line.setAttribute("points", `${edge},${y} ${edge - side * 18},${y} ${it.p.x},${it.p.y}`);
        it.dot.setAttribute("cx", String(it.p.x));
        it.dot.setAttribute("cy", String(it.p.y));
      }
    }
  });

  setActive(false);
  setAmount(0);
  select(selected);
  document.documentElement.dataset.ready = "true";
  requestAnimationFrame(() => requestAnimationFrame(() => performance.mark("exhibit-drawn")));
  // read by the test and measurement scripts
  (window as any).__atmos = { stage, groups, getAmount: () => amount, getSelected: () => selected, camera: () => ({ azimuth, elevation, zoom }),
    screenOf: (id: string) => { model.updateMatrixWorld(true); return project(stage, host, new THREE.Box3().setFromObject(groups.get(id)!).getCenter(new THREE.Vector3())); } };
}
main();
