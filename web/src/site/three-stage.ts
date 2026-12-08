// WebGL stage for the drone exhibit: generated studio lighting (no downloaded HDRI), AgX tone mapping, soft shadows, render-on-demand.
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";

import { motionOff } from "./shell.ts";
export const reducedMotion = motionOff;
export const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
export const base = import.meta.env.BASE_URL;

export function webglAvailable() {
  try {
    return !!document.createElement("canvas").getContext("webgl2") && !new URLSearchParams(location.search).has("nowebgl");
  } catch {
    return false;
  }
}

export interface Stage {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  invalidate(): void;
  tween(seconds: number, step: (t: number) => void, easing?: (t: number) => number): Promise<void>;
  cancelTweens(): void;
  onFrame: (() => void)[];
  stats: { firstRenderMs: number; frames: number; frameMs: number[] };
}

export function createStage(host: HTMLElement, fov = 30): Stage {
  const phone = matchMedia("(max-width: 600px)").matches;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(devicePixelRatio, phone ? 1.5 : 2));
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.18; // matched by eye to the Blender studio still
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  host.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.85;
  pmrem.dispose();
  const camera = new THREE.PerspectiveCamera(fov, 1, 0.1, 200);

  let pending = false, visible = true, disposed = false;
  const tweens = new Set<{ start: number; seconds: number; step: (t: number) => void; done: () => void; easing: (t: number) => number }>();
  const stats = { firstRenderMs: 0, frames: 0, frameMs: [] as number[] };
  const stage: Stage = {
    renderer, scene, camera, onFrame: [], stats,
    invalidate() {
      if (!pending && visible && !disposed && !document.hidden) { pending = true; requestAnimationFrame(frame); }
    },
    tween(seconds, step, easing = ease) {
      if (reducedMotion() || seconds <= 0) { step(1); stage.invalidate(); return Promise.resolve(); }
      return new Promise((done) => { tweens.add({ start: performance.now(), seconds, step, done, easing }); stage.invalidate(); });
    },
    cancelTweens() { for (const t of tweens) t.done(); tweens.clear(); },
  };
  let last = 0;
  function frame(now: number) {
    pending = false;
    for (const t of [...tweens]) {
      const f = Math.min(1, Math.max(0, (now - t.start) / (t.seconds * 1000)));
      t.step(t.easing(f));
      if (f >= 1) { tweens.delete(t); t.done(); }
    }
    camera.updateMatrixWorld(); // labels are projected before the draw
    stage.onFrame.forEach((fn) => fn());
    renderer.render(scene, camera);
    if (!stats.frames) stats.firstRenderMs = performance.now();
    stats.frames++;
    if (last && now - last < 100) { stats.frameMs.push(now - last); if (stats.frameMs.length > 600) stats.frameMs.shift(); }
    last = now;
    if (tweens.size) stage.invalidate();
  }
  const resize = () => {
    const { clientWidth: w, clientHeight: h } = host;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    host.dispatchEvent(new CustomEvent("stage-resize"));
    stage.invalidate();
  };
  new ResizeObserver(resize).observe(host);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) stage.invalidate(); }).observe(host);
  document.addEventListener("visibilitychange", () => stage.invalidate());
  addEventListener("pagehide", (e) => {
    if (e.persisted) return;
    disposed = true;
    scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.geometry.dispose();
      for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) m.dispose();
    });
    scene.environment?.dispose();
    renderer.dispose();
  });
  resize();
  return stage;
}

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder); // decoder is bundled, no network dependency

export async function loadModel(name: string) {
  const gltf = await loader.loadAsync(`${base}assets/models/${name}.glb`);
  gltf.scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.castShadow = mesh.receiveShadow = true;
    for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      const mat = m as THREE.MeshStandardMaterial;
      if (mat.emissive && mat.emissiveIntensity > 1) mat.emissiveIntensity = 1.6; // restrained rings
      mat.side = o.name.startsWith("crown") || o.name.startsWith("tuft") ? THREE.DoubleSide : mat.side;
    }
  });
  return gltf.scene;
}

/** Key light with soft shadows, a cool fill and a catcher plane. */
export function lightRig(stage: Stage, floorY: number, extent = 4) {
  const sun = new THREE.DirectionalLight(0xfff1e2, 2.0);
  sun.position.set(-4, 7, 4.5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -extent, right: extent, top: extent, bottom: -extent, near: 0.5, far: 40 });
  sun.shadow.radius = 6;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.02;
  const fill = new THREE.DirectionalLight(0xcfe6ff, 0.7);
  fill.position.set(5, 2, 2);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.ShadowMaterial({ opacity: 0.14, color: 0x16333d }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = floorY;
  floor.receiveShadow = true;
  stage.scene.add(sun, fill, floor);
  return { sun, floor };
}

/** A soft round contact shadow drawn once to a canvas texture. */
export function blob(radius: number, opacity = 0.34) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  const grad = g.createRadialGradient(64, 64, 4, 64, 64, 64);
  grad.addColorStop(0, `rgba(22,51,61,${opacity})`);
  grad.addColorStop(1, "rgba(22,51,61,0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(radius * 2, radius * 2),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  mesh.rotation.x = -Math.PI / 2;
  mesh.renderOrder = 1;
  return mesh;
}

/** Screen position of a world point, in CSS pixels relative to the host. */
export function project(stage: Stage, host: HTMLElement, point: THREE.Vector3) {
  const p = point.clone().project(stage.camera);
  return { x: (p.x * 0.5 + 0.5) * host.clientWidth, y: (-p.y * 0.5 + 0.5) * host.clientHeight, behind: p.z > 1 };
}
