// Build-time page assembly: shared header, footer and "next" bands, plus every research number in static
// HTML filled from the exported data files. Each number keeps its file and key in data-claim, so the
// Python claims checker can verify the rendered page.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Plugin } from "vite";
import { format, type Fmt } from "../src/format.ts";

const DATA = resolve(import.meta.dirname, "../public/data");
const BASE = "/the-case-for-flight/";
const cache = new Map<string, any>();
const json = (file: string) => {
  if (!cache.has(file)) cache.set(file, JSON.parse(readFileSync(resolve(DATA, file), "utf8")));
  return cache.get(file);
};

function pointer(file: string, ptr: string) {
  let node = json(file);
  for (const part of ptr.replace(/^\//, "").split("/")) {
    if (node == null || !(part in node)) throw new Error(`site-plugin: ${file}#${ptr} not found`);
    node = node[part];
  }
  return node;
}

export const PAGES = [
  { id: "home", href: "", label: "Home" },
  { id: "drone", href: "drone/", label: "Inside the Drone" },
  { id: "decision", href: "decision/", label: "Decision Lab" },
  { id: "weather", href: "weather/", label: "Weather & Risk" },
  { id: "network", href: "network/", label: "A Day in the Network" },
  { id: "evidence", href: "evidence/", label: "Evidence" },
];

export const MARK = `<svg class="mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path d="M3 25 C 9 25, 12 24, 16 21" fill="none" stroke="#16333D" stroke-width="2.6" stroke-linecap="round"/><path d="M16 21 C 20 12, 24 8, 29 6" fill="none" stroke="#1756D1" stroke-width="2.6" stroke-linecap="round" stroke-dasharray="3.2 3.4"/><circle cx="16" cy="21" r="2.6" fill="#1756D1"/></svg>`;

function nav(active: string) {
  const links = PAGES.map((p) => `<li><a href="${BASE}${p.href}"${p.id === active ? ' aria-current="page"' : ""}>${p.label}</a></li>`).join("");
  return `<a class="skip" href="#main">Skip to content</a>
<header class="site-head"><div class="wrap head-row">
  <a class="wordmark" href="${BASE}" aria-label="The Case for Flight">${MARK}<span>The Case for Flight</span></a>
  <button type="button" class="menu-button" aria-expanded="false" aria-controls="site-nav"><span class="menu-icon" aria-hidden="true"></span>Menu</button>
  <nav id="site-nav" class="site-nav" aria-label="Main"><ul>${links}</ul></nav>
</div></header>`;
}

function footer() {
  return `<footer class="site-foot"><div class="wrap foot-grid">
  <div><a class="wordmark" href="${BASE}" aria-label="The Case for Flight">${MARK}<span>The Case for Flight</span></a>
    <p>An independent study of drone parcel delivery for Abu Dhabi businesses. Built by Akash Gajjar with AI assistance (Claude). Research design, decisions and review by Akash.</p></div>
  <ul class="foot-links">${PAGES.map((p) => `<li><a href="${BASE}${p.href}">${p.label}</a></li>`).join("")}<li><a href="${BASE}summary/">60-second summary</a></li><li><a href="https://github.com/akashgajjar07-hue/the-case-for-flight">Code and data</a></li></ul>
  <div class="foot-meta"><button type="button" class="pause-toggle" aria-pressed="false" data-pause>Pause motion</button>
    <p class="muted">Permission to operate: Unknown. Safety: Not assessed. Costs are stated assumptions, not market quotes.</p></div>
</div></footer>`;
}

function next(href: string, label: string, question: string) {
  return `<section class="next-band" aria-label="Next page"><div class="wrap"><a href="${BASE}${href}"><span class="eyebrow">Next</span><span class="next-title">${label}</span><span class="next-q">${question}</span><span class="next-arrow" aria-hidden="true">→</span></a></div></section>`;
}

/** {{r:file#/ptr|fmt}}  {{h:headline_id/key|fmt}}  {{i:constant|fmt}}  {{d:text}} (identifier, not a claim) */
function tokens(html: string) {
  return html.replace(/\{\{(\w):([^}|]+)(?:\|(\w+))?\}\}/g, (_, kind: string, ref: string, fmt: Fmt = "str") => {
    if (kind === "d") return `<span data-noclaim="id">${ref}</span>`;
    if (kind === "i") {
      const v = json("atmos/parcel.json")[ref];
      if (v === undefined) throw new Error(`site-plugin: illustrative ${ref} missing`);
      return `<span class="num" data-claim="illustrative:${ref}|${fmt}">${format(v, fmt)}</span>`;
    }
    let file: string, ptr: string;
    if (kind === "h") {
      const [id, ...rest] = ref.split("/");
      const i = json("atmos/gate1.json").headlines.findIndex((h: any) => h.id === id);
      if (i < 0) throw new Error(`site-plugin: headline ${id} missing`);
      [file, ptr] = ["atmos/gate1.json", `/headlines/${i}/value/${rest.join("/")}`];
    } else [file, ptr] = ref.split("#");
    return `<span class="num" data-claim="result:${file}#${ptr}|${fmt}">${format(pointer(file, ptr), fmt)}</span>`;
  });
}

export function sitePlugin(): Plugin {
  return {
    name: "case-for-flight-site",
    transformIndexHtml: {
      order: "pre",
      handler(html) {
        cache.clear();
        return tokens(html
          .replace(/<!--@nav:(\w+)-->/, (_, a) => nav(a))
          .replace("<!--@footer-->", footer())
          .replace(/<!--@next:([^|]*)\|([^|]+)\|([^>]+)-->/, (_, h, l, q) => next(h, l, q))
          .replace("<!--@head-->", `<meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#F8F9F6"><link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
  <script>document.documentElement.classList.add("js");try{if(localStorage.getItem("cff-motion")==="paused")document.documentElement.dataset.motion="paused"}catch(e){}</script>`));
      },
    },
  };
}
