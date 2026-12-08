// The 3D concept aircraft. Lazy-loaded by the Inside the Drone page only.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { blob, createStage, lightRig, loadModel, project, reducedMotion } from "./three-stage.ts";

export const NAMES: Record<string, string> = {
  shell: "Top cover", battery: "Battery pack", electronics: "Flight computer", sensors: "Cameras and sensors", frame: "Frame and arms",
  motors: "Motors", rotors: "Rotors", cargo: "Cargo cradle", landing: "Landing gear",
};
// a soft spring: settles in about 0.9 s with a small, non-crossing overshoot
const spring = (t: number) => (t >= 1 ? 1 : 1 - Math.exp(-7 * t) * Math.cos(5.2 * t) * (1 - t * 0.15));
const glide = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

export interface Viewer {
  select(id: string | null): void; explode(to: number): Promise<void>; setAmount(a: number): void; view(name: string): Promise<void>;
  reset(): void; zoomBy(f: number): void; setActive(on: boolean): void; amount(): number; camera(): { azimuth: number; elevation: number; zoom: number };
  screenOf(id: string): { x: number; y: number }; hitPoint(id: string): { x: number; y: number } | null; stats: any; groups: Map<string, THREE.Object3D>;
}

export async function mountViewer(host: HTMLElement, onPick: (id: string | null) => void, onChange: (amount: number) => void): Promise<Viewer> {
  const stage = createStage(host, 28);
  lightRig(stage, -0.71, 3.5);
  const shadow = blob(1.5, 0.3);
  shadow.position.y = -0.705;
  stage.scene.add(shadow);
  const model = await loadModel("drone");
  stage.scene.add(model);
  const canvas = stage.renderer.domElement;

  const groups = new Map<string, THREE.Object3D>();
  model.traverse((o) => { if (o.userData.explode_offset) groups.set(o.userData.semantic_id, o); });
  const origin = new Map([...groups].map(([id, g]) => [id, g.position.clone()]));
  const offset = new Map([...groups].map(([id, g]) => [id, new THREE.Vector3().fromArray(g.userData.explode_offset)]));
  // rotors also move outward along their arm, so blades never cross the motors when taken apart
  const hubs = [...groups.get("rotors")!.children].map((p) => ({ p, home: p.position.clone(), out: new THREE.Vector3(p.position.x, 0, p.position.z).normalize().multiplyScalar(0.34) }));
  const partOf = (o: THREE.Object3D | null): string | null => (!o ? null : o.userData.semantic_id ?? partOf(o.parent));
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

  /* ---- camera: the whole aircraft always fits ---- */
  const controls = new OrbitControls(stage.camera, canvas);
  controls.enablePan = false;
  controls.minPolarAngle = 0.05;
  controls.maxPolarAngle = Math.PI * 0.62;
  controls.enabled = false;
  let amount = 0, zoom = 1, spinning = false, touched = false;
  const VIEWS: Record<string, [number, number]> = { three: [-32, 20], front: [0, 7], top: [0, 86] };
  let [azimuth, elevation] = VIEWS.three;
  const fit = () => {
    const half = THREE.MathUtils.degToRad(stage.camera.fov / 2);
    const halfW = Math.atan(Math.tan(half) * stage.camera.aspect);
    const width = 1.62 + 0.36 * amount, height = 0.72 + 1.18 * amount;
    return Math.max(width / Math.tan(halfW), height / Math.tan(half)) + 0.9;
  };
  const target = () => new THREE.Vector3(0, -0.12 - 0.1 * amount, 0);
  function place() {
    const d = fit() * zoom, a = THREE.MathUtils.degToRad(azimuth), e = THREE.MathUtils.degToRad(elevation);
    controls.target.copy(target());
    stage.camera.position.set(Math.sin(a) * Math.cos(e) * d, Math.sin(e) * d, Math.cos(a) * Math.cos(e) * d).add(controls.target);
    stage.camera.lookAt(controls.target);
    controls.minDistance = fit() * 0.45;
    controls.maxDistance = fit() * 1.8;
    stage.invalidate();
  }
  controls.addEventListener("change", () => {
    const v = stage.camera.position.clone().sub(controls.target);
    azimuth = THREE.MathUtils.radToDeg(Math.atan2(v.x, v.z));
    elevation = THREE.MathUtils.radToDeg(Math.asin(v.y / v.length()));
    zoom = v.length() / fit();
    stage.invalidate();
  });
  host.addEventListener("stage-resize", place);

  /* ---- explode from stored transforms, so repeats cannot drift ---- */
  function setAmount(a: number) {
    amount = a;
    for (const [id, g] of groups) g.position.copy(origin.get(id)!).addScaledVector(offset.get(id)!, a);
    for (const h of hubs) h.p.position.copy(h.home).addScaledVector(h.out, Math.max(0, a));
    shadow.position.y = -0.705 - a;
    stage.scene.children.forEach((c) => { if ((c as THREE.Mesh).isMesh && c !== shadow && c !== model) c.position.y = -0.71 - a; });
    place();
    onChange(a);
  }
  const explode = (to: number) => { stage.cancelTweens(); const from = amount; return stage.tween(0.9, (t) => setAmount(t === 1 ? to : from + (to - from) * t), to > from ? spring : glide); };
  function view(name: string) {
    const [a, e] = VIEWS[name], fromA = azimuth, fromE = elevation, fromZ = zoom;
    const turn = ((a - fromA + 540) % 360) - 180;
    return stage.tween(0.7, (t) => { azimuth = t === 1 ? a : fromA + turn * t; elevation = fromE + (e - fromE) * t; zoom = fromZ + (1 - fromZ) * t; place(); }, glide);
  }
  const zoomBy = (f: number) => { stop(); zoom = THREE.MathUtils.clamp(zoom * f, 0.45, 1.8); place(); };

  /* ---- selection: others fade to 35%, the chosen part glows cobalt ---- */
  function select(id: string | null) {
    for (const [part, list] of materials) for (const m of list) {
      const on = part === id;
      m.emissive.copy(on ? new THREE.Color(0x1756d1) : m.userData.emissive);
      m.emissiveIntensity = on ? Math.max(0.42, m.userData.intensity) : m.userData.intensity;
      m.transparent = !!id && !on;
      m.opacity = id && !on ? 0.35 : 1;
      m.depthWrite = !(id && !on);
      m.needsUpdate = true;
    }
    stage.invalidate();
  }
  const ray = new THREE.Raycaster();
  let down: [number, number] | null = null;
  canvas.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; stop(); });
  canvas.addEventListener("pointerup", (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) return;
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), stage.camera);
    const hit = ray.intersectObject(model, true).find((h) => !(h.object as THREE.Mesh).material || ((h.object as THREE.Mesh).material as THREE.Material).opacity > 0.5) ?? ray.intersectObject(model, true)[0];
    onPick(partOf(hit?.object ?? null));
  });

  /* ---- deliberate activation; the page keeps scrolling ---- */
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "3D concept aircraft. When exploring, arrow keys turn it and plus or minus zoom.");
  canvas.tabIndex = 0;
  let active = false;
  function setActive(on: boolean) {
    active = on;
    controls.enabled = on;
    canvas.style.touchAction = on ? "none" : "pan-y";
    if (on && !touched) { touched = true; spinning = !reducedMotion(); stage.invalidate(); }
    if (!on) stop();
  }
  function stop() { spinning = false; }
  host.addEventListener("wheel", (e) => {
    if (!(e.ctrlKey || e.metaKey)) { e.stopPropagation(); return; }
    e.preventDefault(); e.stopPropagation(); zoomBy(e.deltaY > 0 ? 1.08 : 0.93);
  }, { capture: true, passive: false });
  canvas.addEventListener("keydown", (e) => {
    const steps: Record<string, () => void> = {
      ArrowLeft: () => (azimuth -= 12), ArrowRight: () => (azimuth += 12),
      ArrowUp: () => (elevation = Math.min(86, elevation + 8)), ArrowDown: () => (elevation = Math.max(-18, elevation - 8)),
      "+": () => zoomBy(0.82), "=": () => zoomBy(0.82), "-": () => zoomBy(1.22),
    };
    if (!steps[e.key]) return;
    e.preventDefault(); stop(); steps[e.key](); place();
  });
  // slow turntable after the first interaction; any input stops it for good
  let lastSpin = 0;
  stage.onFrame.push(() => {
    const now = performance.now();
    if (spinning && !reducedMotion()) {
      if (lastSpin) azimuth += Math.min(0.05, (now - lastSpin) / 1000) * 7;
      lastSpin = now;
      place();
    } else lastSpin = 0;
  });
  addEventListener("keydown", () => stop());
  addEventListener("pointerdown", () => stop(), true); // any input ends the turntable, not only input on the canvas

  setAmount(0);
  document.documentElement.dataset.viewer = "ready";
  requestAnimationFrame(() => requestAnimationFrame(() => performance.mark("exhibit-drawn")));
  return {
    select, explode, setAmount: (a) => { stage.cancelTweens(); stop(); setAmount(a); }, view: (n) => { stop(); return view(n); }, zoomBy, setActive,
    reset: () => { stop(); select(null); explode(0); view("three"); },
    amount: () => amount, camera: () => ({ azimuth, elevation, zoom }), stats: stage.stats, groups,
    // a screen point where a click really lands on this part (used by tests and the label lines)
    hitPoint: (id: string) => {
      model.updateMatrixWorld(true);
      const r = canvas.getBoundingClientRect(), v = new THREE.Vector3();
      const meshes: THREE.Mesh[] = [];
      groups.get(id)!.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });
      const samples: THREE.Vector3[] = [];
      for (const m of meshes) {
        const pos = m.geometry.getAttribute("position");
        const step = Math.max(1, Math.floor(pos.count / 24));
        for (let i = 0; i < pos.count; i += step) samples.push(new THREE.Vector3().fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld));
      }
      // nearest to the camera first: those are the least likely to be hidden behind another part
      samples.sort((p, q) => p.distanceToSquared(stage.camera.position) - q.distanceToSquared(stage.camera.position));
      for (const sample of samples) {
        v.copy(sample);
        const p = v.project(stage.camera);
        if (Math.abs(p.x) > 0.98 || Math.abs(p.y) > 0.98) continue;
        // browsers round pointer positions to whole pixels, so verify the whole pixel (and its neighbours) lands on the part
        const px = Math.round(r.left + (p.x * 0.5 + 0.5) * r.width), py = Math.round(r.top + (-p.y * 0.5 + 0.5) * r.height);
        const lands = (x: number, y: number) => {
          ray.setFromCamera(new THREE.Vector2(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1), stage.camera);
          const hit = ray.intersectObject(model, true)[0];
          return !!hit && partOf(hit.object) === id;
        };
        if (lands(px, py) && lands(px - 1, py) && lands(px + 1, py) && lands(px, py - 1) && lands(px, py + 1)) return { x: px - r.left, y: py - r.top };
      }
      return null;
    },
    screenOf: (id) => { model.updateMatrixWorld(true); return project(stage, host, new THREE.Box3().setFromObject(groups.get(id)!).getCenter(new THREE.Vector3())); },
    // used by the page to draw labels each frame
    ...{ stage, model, isActive: () => active },
  } as Viewer & { stage: typeof stage; model: THREE.Object3D; isActive: () => boolean };
}
