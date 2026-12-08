// Shared behaviour for every page: menu sheet, Pause motion, scroll reveals and small helpers.
import "./site.css";

const KEY = "cff-motion";
const store = {
  get: () => { try { return localStorage.getItem(KEY); } catch { return null; } },
  set: (v: string) => { try { localStorage.setItem(KEY, v); } catch { /* storage blocked: the toggle still works for this page */ } },
};

export const motionOff = () => matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.dataset.motion === "paused";
const listeners: ((off: boolean) => void)[] = [];
export const onMotionChange = (fn: (off: boolean) => void) => listeners.push(fn);

export const PROV = {
  observed: "Observed", assumption: "Assumption", calculation: "Calculation", simulation: "Simulation", illustration: "Illustration",
} as const;
const PROV_TITLE: Record<keyof typeof PROV, string> = {
  observed: "Decoded airport weather records.",
  assumption: "A value we chose. Stated so you can change your mind about it.",
  calculation: "Arithmetic over every tested combination of our assumptions.",
  simulation: "A simulated year of synthetic parcels, run many times.",
  illustration: "A teaching example with round numbers. Not a result.",
};
export const prov = (k: keyof typeof PROV) => `<span class="prov ${k}" data-prov="${k}" title="${PROV_TITLE[k]}">${PROV[k]}</span>`;

/** Animate with the Web Animations API, or jump to the end when motion is off. */
export function animate(el: Element, frames: Keyframe[], ms: number, easing = "cubic-bezier(.65,0,.35,1)", delay = 0): Promise<void> {
  if (motionOff() || ms <= 0) {
    const end = frames[frames.length - 1];
    Object.assign((el as HTMLElement).style, Object.fromEntries(Object.entries(end).filter(([k]) => k !== "offset" && k !== "easing")));
    return Promise.resolve();
  }
  const a = el.animate(frames, { duration: ms, easing, delay, fill: "forwards" });
  return a.finished.then(() => {
    // Safari throws if the element is not rendered (hidden at this width); the end state does not matter then
    try { a.commitStyles?.(); } catch { /* nothing to commit */ }
    a.cancel();
  }, () => undefined);
}
export const wait = (ms: number) => (motionOff() ? Promise.resolve() : new Promise<void>((r) => setTimeout(r, ms)));

function initMenu() {
  const button = document.querySelector<HTMLButtonElement>(".menu-button");
  const nav = document.getElementById("site-nav");
  if (!button || !nav) return;
  const set = (open: boolean) => {
    button.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("open", open);
    document.body.style.overflow = open ? "hidden" : "";
  };
  button.addEventListener("click", () => set(button.getAttribute("aria-expanded") !== "true"));
  addEventListener("keydown", (e) => { if (e.key === "Escape" && nav.classList.contains("open")) { set(false); button.focus(); } });
  matchMedia("(min-width: 1101px)").addEventListener("change", () => set(false));
}

function initPause() {
  const root = document.documentElement;
  const buttons = [...document.querySelectorAll<HTMLButtonElement>("[data-pause]")];
  const apply = (paused: boolean) => {
    if (paused) root.dataset.motion = "paused"; else delete root.dataset.motion;
    buttons.forEach((b) => { b.setAttribute("aria-pressed", String(paused)); b.textContent = paused ? "Motion paused" : "Pause motion"; });
    listeners.forEach((fn) => fn(motionOff()));
  };
  apply(store.get() === "paused");
  buttons.forEach((b) => b.addEventListener("click", () => {
    const paused = root.dataset.motion !== "paused";
    store.set(paused ? "paused" : "on");
    apply(paused);
  }));
}

function initReveal() {
  const items = document.querySelectorAll(".reveal");
  if (!("IntersectionObserver" in window)) { items.forEach((el) => el.classList.add("in")); return; }
  const io = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  items.forEach((el) => io.observe(el));
}

/** Run when visible only. Returns a function that reports visibility. */
export function whenVisible(el: Element, fn: (visible: boolean) => void) {
  const io = new IntersectionObserver(([e]) => fn(e.isIntersecting));
  io.observe(el);
}

export function initShell() {
  initMenu();
  initPause();
  initReveal();
  // old one-page anchors move to their new pages
  const old: Record<string, string> = { "#invest": "decision/", "#fleet": "decision/", "#changes": "decision/", "#sky": "weather/", "#replay": "network/", "#evidence": "evidence/", "#parcel": "#parcel-test" };
  if (location.pathname.endsWith("/the-case-for-flight/") && old[location.hash]?.endsWith("/")) location.replace(import.meta.env.BASE_URL + old[location.hash]);
}

/** Wide tables scroll sideways on phones; make each scroller reachable by keyboard. */
function scrollRegions(root: ParentNode = document) {
  root.querySelectorAll<HTMLElement>(".scroll-x:not([tabindex])").forEach((el) => {
    el.tabIndex = 0;
    el.setAttribute("role", "region");
    el.setAttribute("aria-label", el.querySelector("caption")?.textContent || "Scrollable table");
  });
}

export function ready() {
  scrollRegions();
  new MutationObserver(() => scrollRegions()).observe(document.body, { childList: true, subtree: true });
  document.documentElement.dataset.ready = "true";
}
