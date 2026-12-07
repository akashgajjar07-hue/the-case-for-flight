// The loading bay: one parcel, two situations. An arithmetic illustration, not a simulation result.
import * as THREE from "three";
import { base, blob, createStage, lightRig, loadModel, project, reducedMotion, webglAvailable } from "./three-stage.ts";

interface Constants { handling: number; dedicated: number; attempt: number; fallback_prob: number; drone_expected: number; standard_loss: number; urgent_gain: number; van_parcels_atmos: number }
type Case = "van" | "courier";

const $ = <T extends HTMLElement = HTMLElement>(s: string) => document.querySelector(s) as T;
const aed = (v: number) => `AED ${Math.abs(v)}`;

async function main() {
  const c: Constants = await (await fetch(`${base}data/atmos/parcel.json`)).json();
  const num = (key: keyof Constants) => `<span class="num" data-claim="illustrative:${key}|aed">${aed(c[key])}</span>`;
  const CASES = {
    van: {
      question: `A van is already leaving with ${c.van_parcels_atmos} parcels. Is it cheaper to fly one of them?`,
      avoided: ["Road cost you avoid", "handling" as const, "Only the handling. The van still goes."],
      verdict: [`Pay`, "standard_loss" as const, "more", "loss"],
      answer: "road",
    },
    courier: {
      question: "A courier van would leave with just this one parcel. Is it cheaper to fly it?",
      avoided: ["Road cost you avoid", "dedicated" as const, "The whole courier trip is cancelled."],
      verdict: [`Save`, "urgent_gain" as const, "per parcel", "gain"],
      answer: "drone",
    },
  };
  let current: Case = "van", run = 0;
  let scene3d: Awaited<ReturnType<typeof build>> | null = null;

  const rows = () => [...document.querySelectorAll<HTMLElement>("#ledger li")];
  function ledger() {
    const k = CASES[current];
    $("#ledger").innerHTML = `
      <li><span>${k.avoided[0]}</span><strong>${num(k.avoided[1] as keyof Constants)}</strong><span class="note">${k.avoided[2]}</span></li>
      <li><span>Expected drone cost</span><strong>${num("drone_expected")}</strong><span class="note">${num("attempt")} per attempt, plus a 1-in-12 chance of a ${num("dedicated")} backup courier.</span></li>
      <li class="result ${k.verdict[3]}"><span>${k.verdict[3] === "loss" ? "⚠ So flying it" : "✓ So flying it"}</span><strong>${k.verdict[0]} ${num(k.verdict[1] as keyof Constants)}</strong><span class="note">${k.verdict[2] === "more" ? "extra for this parcel" : "on this parcel, before ownership costs"}</span></li>`;
  }

  function setCase(next: Case) {
    current = next;
    run++;
    $("#question").textContent = CASES[next].question;
    document.querySelectorAll<HTMLButtonElement>("[data-case]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.case === next)));
    document.querySelectorAll<HTMLButtonElement>("[data-guess]").forEach((b) => b.setAttribute("aria-pressed", "false"));
    $("#feedback").textContent = "";
    $("#replay").hidden = true;
    ledger();
    scene3d?.reset(next);
  }

  async function reveal(guess: string) {
    const mine = ++run;
    document.querySelectorAll<HTMLButtonElement>("[data-guess]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.guess === guess)));
    const k = CASES[current];
    ledger();
    scene3d?.reset(current);
    $("#feedback").textContent = "Watch the bay.";
    await scene3d?.play(current, () => mine === run);
    if (mine !== run) return;
    for (const [i, row] of rows().entries()) {
      if (!reducedMotion() && i) await new Promise((r) => setTimeout(r, 300));
      if (mine !== run) return;
      row.classList.add("shown");
    }
    const right = guess === k.answer;
    $("#feedback").textContent = `${right ? "You called it." : "Not this time."} ${k.answer === "road" ? "Road is cheaper here." : "The drone is cheaper here."}`;
    $("#replay").hidden = false;
    document.documentElement.dataset.revealed = current;
    await scene3d?.leave(() => mine === run);
  }

  document.querySelectorAll<HTMLButtonElement>("[data-case]").forEach((b) => b.addEventListener("click", () => setCase(b.dataset.case as Case)));
  document.querySelectorAll<HTMLButtonElement>("[data-guess]").forEach((b) => b.addEventListener("click", () => reveal(b.dataset.guess!)));
  $("#replay").addEventListener("click", () => reveal(document.querySelector<HTMLButtonElement>('[data-guess][aria-pressed="true"]')?.dataset.guess ?? CASES[current].answer));

  const host = $("#stage");
  if (webglAvailable()) scene3d = await build(host, c.van_parcels_atmos);
  else {
    host.classList.add("fallback");
    host.style.height = "auto";
    host.innerHTML = `<img src="${base}atmos/art/bay-still.webp" width="1600" height="900" alt="Still image of the loading bay: a van with parcels, a courier van, a drone and one parcel on a lit stand.">`;
  }
  setCase("van");
  document.documentElement.dataset.ready = "true";
  requestAnimationFrame(() => requestAnimationFrame(() => performance.mark("exhibit-drawn")));
}

async function build(host: HTMLElement, vanParcels: number) {
  const stage = createStage(host, 26);
  const { sun } = lightRig(stage, -0.31, 11);
  sun.position.set(-7, 12, 9);
  const [bay, kitScene, air] = await Promise.all([loadModel("bay"), loadModel("vehicles"), loadModel("drone")]);
  stage.scene.add(bay);
  const get = (name: string) => kitScene.getObjectByName(name)!;
  // glTF is Y-up: x is left/right, z is towards the viewer. Vehicles are modelled driving towards -x.
  const van = get("van"), courier = get("courier"), parcel = get("parcel"), plinth = get("plinth");
  stage.scene.add(van, courier, parcel, plinth, air);
  van.scale.setScalar(0.92);
  courier.scale.setScalar(0.92);
  plinth.position.set(0.55, 0, 0.35);
  plinth.scale.setScalar(0.95);
  parcel.scale.setScalar(1.15);
  air.scale.setScalar(0.92);

  // the van's other parcels ride on its roof rack so they can be counted
  const rack = new THREE.Group();
  const others = vanParcels - 1;
  for (let i = 0; i < others; i++) {
    const p = parcel.clone();
    p.scale.setScalar(0.9);
    const col = i % 5, rowIndex = Math.floor(i / 5);
    p.position.set(-0.2 + col * 0.52, 2.42 + 0.01, rowIndex ? -0.3 : 0.28);
    rack.add(p);
  }
  van.add(rack);

  const dronePad = blob(1.3, 0.3), vanShadow = blob(2.6, 0.28), courierShadow = blob(2.0, 0.28);
  vanShadow.scale.set(1.15, 0.55, 1);
  courierShadow.scale.set(1.15, 0.6, 1);
  stage.scene.add(dronePad, vanShadow, courierShadow);

  const tags = { van: $("#tag-van"), courier: $("#tag-courier"), parcel: $("#tag-parcel") };
  const PARCEL_HOME = new THREE.Vector3(0.55, 0.342, 0.35);
  const PICK = new THREE.Vector3(0.55, 1.62, 0.35);          // drone hovering with its cradle just above the parcel
  // narrow screens keep the same story in a tighter space
  const WIDE = { half: 8.0, vanX: -3.7, vanGo: 5.2, courierX: -2.7, courierBack: -4.9, waitX: 3.6, lookX: 0 };
  const NARROW = { half: 4.4, vanX: -1.9, vanGo: 3.2, courierX: -1.6, courierBack: -2.6, waitX: 2.7, lookX: 0.1 };
  let layout = host.clientWidth / host.clientHeight < 1.1 ? NARROW : WIDE;
  const WAIT = new THREE.Vector3(layout.waitX, 2.15, 0.2);
  const inCradle = () => air.position.clone().add(new THREE.Vector3(0, -0.452 * 0.92, -0.04 * 0.92));
  const VAN_HOME = new THREE.Vector3(-3.7, 0, -1.9);
  // a cancelled courier fades back: its own material copies, so the other van is untouched
  const faded: THREE.MeshStandardMaterial[] = [];
  courier.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const own = (mesh.material as THREE.MeshStandardMaterial).clone();
    own.userData.colour = own.color.clone();
    mesh.material = own;
    faded.push(own);
  });
  const grey = new THREE.Color(0xb9c4c8);
  function fade(t: number) {
    for (const m of faded) {
      m.color.copy(m.userData.colour).lerp(grey, 0.85 * t);
    }
  }
  const rolls = (v: THREE.Object3D, distance: number) => v.children.forEach((w) => { if (w.name.startsWith("wheel_")) w.rotation.z = distance / 0.34; });

  function after() {
    vanShadow.position.set(van.position.x, 0.02, van.position.z);
    courierShadow.position.set(courier.position.x, 0.02, courier.position.z);
    courierShadow.rotation.z = courier.rotation.y;
    dronePad.position.set(air.position.x, 0.025, air.position.z);
    dronePad.visible = air.position.y < 3.5;
    stage.invalidate();
  }
  function label(el: HTMLElement, text: string, at: THREE.Vector3, warn = false) {
    el.hidden = !text;
    if (!text) return;
    el.textContent = text;
    el.classList.toggle("warn", warn);
    const p = project(stage, host, at);
    const half = el.offsetWidth / 2 + 8;
    el.style.left = `${Math.min(Math.max(p.x, half), host.clientWidth - half)}px`;
    el.style.top = `${Math.max(p.y, 48)}px`;
  }
  let text = { van: "", courier: "", parcel: "", warn: false };
  stage.onFrame.push(() => {
    label(tags.van, text.van, van.position.clone().add(new THREE.Vector3(0, 3.0, 0)));
    label(tags.courier, text.courier, courier.position.clone().add(new THREE.Vector3(0, 2.2, 0)), text.warn);
    label(tags.parcel, text.parcel, parcel.position.clone().add(new THREE.Vector3(0, 0.34, 0)));
  });

  function reset(kind: "van" | "courier") {
    stage.cancelTweens();
    van.visible = rack.visible = kind === "van";
    vanShadow.visible = van.visible;
    courier.visible = courierShadow.visible = kind === "courier";
    WAIT.x = layout.waitX;
    van.position.copy(VAN_HOME).setX(layout.vanX);
    van.rotation.y = Math.PI;                         // nose to the right, along the road
    courier.position.set(layout.courierX, 0, -1.9);
    fade(0);
    courier.rotation.y = Math.PI;
    parcel.position.copy(PARCEL_HOME);
    air.position.copy(WAIT);
    air.rotation.set(0, -0.35, 0);
    rolls(van, 0);
    rolls(courier, 0);
    text = kind === "van"
      ? { van: `Van leaving with ${vanParcels} parcels`, courier: "", parcel: "This one", warn: false }
      : { van: "", courier: "Courier trip for one parcel", parcel: "This one", warn: false };
    after();
  }

  async function play(kind: "van" | "courier", alive: () => boolean) {
    const from = air.position.clone();
    text = { ...text, parcel: "" };
    // the drone comes to the stand
    await stage.tween(0.5, (t) => { air.position.lerpVectors(from, PICK, t); air.rotation.y = -0.35 * (1 - t) + Math.PI / 2 * t; after(); });
    if (!alive()) return;
    // 0.8 s: the parcel moves into the cradle
    await stage.tween(0.8, (t) => {
      const to = inCradle();
      parcel.position.lerpVectors(PARCEL_HOME, to, t);
      parcel.scale.setScalar(1.15 - 0.35 * t);
      after();
    });
    if (!alive()) return;
    if (kind === "van") {
      // 0.6 s: the van still departs, with the other parcels
      text = { ...text, van: `Van still goes, with ${vanParcels - 1}` };
      const start = van.position.x;
      await stage.tween(0.6, (t) => { van.position.x = start + layout.vanGo * t; rolls(van, -layout.vanGo * t); after(); });
    } else {
      // 0.6 s: the courier trip is cancelled and the van pulls aside
      const start = courier.position.clone();
      await stage.tween(0.6, (t) => { courier.position.x = start.x + (layout.courierBack - start.x) * t; rolls(courier, 2.2 * t); fade(t); after(); });
      if (!alive()) return;
      text = { ...text, courier: "✕ Courier trip cancelled", warn: true };
      stage.invalidate();
    }
  }

  async function leave(alive: () => boolean) {
    const from = air.position.clone(), vanFrom = van.position.x;
    await stage.tween(1.1, (t) => {
      if (!alive()) return;
      air.position.lerpVectors(from, new THREE.Vector3(van.visible ? -layout.half * 0.36 : layout.half * 0.4, 3.45, 0), t);
      parcel.position.copy(inCradle());
      if (van.visible) { van.position.x = vanFrom + 2.6 * t; rolls(van, -(layout.vanGo + 2.6 * t)); }
      after();
    });
  }

  const frameCamera = () => {
    const half = THREE.MathUtils.degToRad(stage.camera.fov / 2);
    const halfW = Math.atan(Math.tan(half) * stage.camera.aspect);
    layout = stage.camera.aspect < 1.1 ? NARROW : WIDE;
    const d = Math.max(layout.half / Math.tan(halfW), 3.4 / Math.tan(half));
    const look = new THREE.Vector3(layout.lookX, 1.05, -0.4);
    stage.camera.position.set(0.12 * d, 0.34 * d, 0.93 * d).add(look);
    stage.camera.lookAt(look);
    stage.invalidate();
  };
  host.addEventListener("stage-resize", frameCamera);
  frameCamera();
  (window as any).__atmos = { stage, state: () => ({ van: van.position.toArray(), courier: courier.position.toArray(), drone: air.position.toArray(), parcel: parcel.position.toArray(), vanVisible: van.visible, rack: rack.children.length, labels: { ...text } }) };
  return { reset, play, leave };
}
main();
