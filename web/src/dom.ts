import { format, type Fmt } from "./format.ts";

export const $ = <T extends Element = HTMLElement>(sel: string, root: ParentNode = document) => root.querySelector(sel) as T;
export const $$ = <T extends Element = HTMLElement>(sel: string, root: ParentNode = document) => [...root.querySelectorAll(sel)] as T[];

export const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

const base = import.meta.env.BASE_URL;
export async function load<T = any>(name: string): Promise<T> {
  const res = await fetch(`${base}data/${name}`);
  if (!res.ok) throw new Error(`could not load ${name}`);
  return res.json();
}

/** A research number: always carries the file and key it came from. */
export function num(file: string, pointer: (string | number)[], value: number | string, fmt: Fmt, plain = false): string {
  const claim = `result:${file}#/${pointer.join("/")}|${fmt}`;
  const shown = format(value, fmt);
  return plain
    ? `<span class="num" data-claim="${claim}">${shown}</span>`
    : `<button type="button" class="num ev" data-claim="${claim}" aria-label="${shown}: show evidence">${shown}</button>`;
}

export const BADGES = {
  simulated: ["Simulated", "Discrete-event simulation of synthetic shipments with assumed costs."],
  analytic: ["Analytic estimate", "Closed-form arithmetic over the assumption grid. Not a simulation."],
  illustration: ["Arithmetic illustration", "A teaching example with round numbers. Not a result."],
  observed: ["Observed record", "Decoded airport weather reports. A proxy for exposure, not aircraft availability."],
} as const;

export const badge = (kind: keyof typeof BADGES) =>
  `<span class="badge badge-${kind}" data-badge="${kind}" title="${BADGES[kind][1]}">${BADGES[kind][0]}</span>`;

/** Radio-style segmented control. */
export function segmented(el: HTMLElement, legend: string, options: { value: string; html: string }[], value: string, onPick: (v: string) => void) {
  const name = el.id || legend.replace(/\W+/g, "-");
  el.innerHTML = `<fieldset class="seg"><legend>${legend}</legend><div class="seg-row">${options
    .map((o) => `<label><input type="radio" name="${name}" value="${esc(o.value)}" ${o.value === value ? "checked" : ""}><span>${o.html}</span></label>`)
    .join("")}</div></fieldset>`;
  el.querySelectorAll("input").forEach((input) => input.addEventListener("change", () => onPick((input as HTMLInputElement).value)));
}

export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
