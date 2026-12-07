import { $, reducedMotion } from "./dom.ts";

const STOPS: [number, number][] = [[118, 290], [210, 232], [318, 268], [404, 214], [352, 342], [214, 338]];
const HUB: [number, number] = [70, 360];
const FAR: [number, number] = [396, 108];

function multirotor(id: string) {
  return `<g id="${id}"><path d="M-14-8L14 8M-14 8L14-8" stroke="#29204d" stroke-width="3"/>
    ${[[-16, -9], [16, -9], [-16, 9], [16, 9]].map(([x, y]) => `<ellipse cx="${x}" cy="${y}" rx="10" ry="3.5" fill="#fff" stroke="#29204d" stroke-width="2"/>`).join("")}
    <rect x="-8" y="-6" width="16" height="12" rx="5" fill="#7450e8" stroke="#29204d" stroke-width="2"/></g>`;
}

export function initHero() {
  const road = `M${HUB} ${STOPS.map(([x, y], i) => {
    const [px, py] = i ? STOPS[i - 1] : HUB;
    return `L${x} ${py} L${x} ${y}`.replace(`L${px} ${py} `, "");
  }).join(" ")} L${HUB[0]} ${STOPS.at(-1)![1]} L${HUB}`;
  const arc = `M${HUB[0]} ${HUB[1] - 20} C 90 150, 250 60, ${FAR[0]} ${FAR[1]}`;
  const facility = ([x, y]: [number, number], i: number, far = false) =>
    `<g transform="translate(${x} ${y})"><rect x="-13" y="-26" width="26" height="22" rx="3" fill="#fff" stroke="#29204d" stroke-width="2"/><path d="M-13-26L0-36L13-26Z" fill="#ddd6fe" stroke="#29204d" stroke-width="2"/>
     <circle class="dot" id="drop-${far ? "far" : i}" r="6" fill="#fff" stroke="#29204d" stroke-width="2"/></g>`;
  $("#hero-scene").innerHTML = `<svg viewBox="0 0 480 400" role="img" aria-label="Schematic: one van carries several parcels around a loop of sites while one drone flies a single parcel to a distant site.">
    <defs><pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3" fill="#ddd6fe"/></pattern></defs>
    <rect x="0" y="0" width="480" height="400" rx="20" fill="#fff" stroke="#ddd6fe"/>
    <rect x="12" y="190" width="456" height="196" rx="14" fill="url(#dots)"/>
    <rect x="12" y="36" width="456" height="40" rx="20" fill="#c5f3fa" opacity="0.65"/><rect x="48" y="90" width="420" height="30" rx="15" fill="#c5f3fa" opacity="0.45"/><rect x="12" y="134" width="360" height="20" rx="10" fill="#c5f3fa" opacity="0.3"/>
    <text x="30" y="61" font-size="12" fill="#29204d" font-family="IBM Plex Mono, monospace">airspace: permission unknown</text>
    <path id="road" d="${road}" fill="none" stroke="#29204d" stroke-width="3" stroke-linejoin="round"/>
    <path id="arc" d="${arc}" fill="none" stroke="#7450e8" stroke-width="3" stroke-dasharray="2 8" stroke-linecap="round"/>
    ${STOPS.map((s, i) => facility(s, i)).join("")}${facility(FAR, 0, true)}
    <g transform="translate(${HUB})"><rect x="-30" y="-34" width="60" height="34" rx="4" fill="#29204d"/><path d="M-30-34L0-50L30-34Z" fill="#7450e8"/><rect x="-8" y="-20" width="16" height="20" fill="#c5f3fa"/></g>
    <g id="van"><rect x="-20" y="-20" width="28" height="18" rx="3" fill="#29204d"/><path d="M8-14h9l5 7v5H8Z" fill="#ddd6fe" stroke="#29204d" stroke-width="2"/><circle cx="-11" cy="0" r="5" fill="#fff" stroke="#29204d" stroke-width="2.5"/><circle cx="13" cy="0" r="5" fill="#fff" stroke="#29204d" stroke-width="2.5"/></g>
    ${multirotor("uav")}
    <text x="${FAR[0]}" y="${FAR[1] + 24}" text-anchor="middle" font-size="14" fill="#29204d" font-family="IBM Plex Mono, monospace">one urgent parcel</text>
    <text x="270" y="386" text-anchor="middle" font-size="14" fill="#29204d" font-family="IBM Plex Mono, monospace">one van, many parcels</text>
  </svg>`;

  const svg = $<SVGSVGElement>("#hero-scene svg");
  const roadEl = $<SVGPathElement>("#road", svg), arcEl = $<SVGPathElement>("#arc", svg);
  const van = $<SVGGElement>("#van", svg), uav = $<SVGGElement>("#uav", svg);
  const place = (el: SVGGElement, path: SVGPathElement, f: number) => {
    const p = path.getPointAtLength(path.getTotalLength() * Math.min(Math.max(f, 0), 1));
    el.setAttribute("transform", `translate(${p.x} ${p.y})`);
  };
  const reset = () => {
    place(van, roadEl, 0.07);
    uav.setAttribute("transform", `translate(${HUB[0] + 4} ${HUB[1] - 66})`);
    svg.querySelectorAll(".dot").forEach((d) => d.setAttribute("fill", "#fff"));
  };
  reset();
  const lengths = STOPS.map(([x, y]) => {
    const total = roadEl.getTotalLength();
    let best = 0, dist = Infinity;
    for (let s = 0; s <= 400; s++) {
      const p = roadEl.getPointAtLength((total * s) / 400), d = (p.x - x) ** 2 + (p.y - y) ** 2;
      if (d < dist) { dist = d; best = s / 400; }
    }
    return best;
  });
  const button = $<HTMLButtonElement>("#hero-play");
  button.addEventListener("click", () => {
    reset();
    const finish = () => { svg.querySelectorAll(".dot").forEach((d) => d.setAttribute("fill", "#7450e8")); button.disabled = false; button.textContent = "Play it again"; };
    if (reducedMotion()) return finish();
    button.disabled = true;
    const start = performance.now();
    const step = (now: number) => {
      const t = (now - start) / 1000;
      const v = Math.min(t / 6, 1);
      place(van, roadEl, v);
      lengths.forEach((at, i) => { if (v >= at) $(`#drop-${i}`, svg).setAttribute("fill", "#29204d"); });
      if (t < 2) place(uav, arcEl, t / 2);
      else { place(uav, arcEl, 1 - Math.min((t - 2.4) / 2, 1) * (t > 2.4 ? 1 : 0)); $("#drop-far", svg).setAttribute("fill", "#7450e8"); }
      if (t < 6.1) requestAnimationFrame(step); else finish();
    };
    requestAnimationFrame(step);
  });
}
