// Original line illustration, generated in code: petrol lines for buildings and roads, cobalt dashed arcs for air.
// Schematic only: no real places, routes, landmarks or lettering.

export const defs = () => `<defs>
  <linearGradient id="la-ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#EEF7FB"/><stop offset="1" stop-color="#F8F9F6" stop-opacity="0"/></linearGradient>
  <radialGradient id="la-shadow"><stop offset="0" stop-color="#16333D" stop-opacity=".22"/><stop offset="1" stop-color="#16333D" stop-opacity="0"/></radialGradient>
</defs>`;

/** A low logistics depot: flat roof with a canopy overhang and loading doors. */
export function depot(x: number, y: number, w: number, h: number, doors = 3) {
  const roof = 12, over = 16;
  const dw = Math.min(46, (w - 40) / doors - 14), dh = h * 0.56;
  const gap = (w - doors * dw) / (doors + 1);
  const doorsSvg = Array.from({ length: doors }, (_, i) => {
    const dx = x + gap + i * (dw + gap);
    const slats = [0.3, 0.55, 0.8].map((f) => `<line x1="${dx + 3}" x2="${dx + dw - 3}" y1="${y + h - dh + dh * f}" y2="${y + h - dh + dh * f}" class="stroke" stroke-width="1"/>`).join("");
    return `<rect class="door" x="${dx}" y="${y + h - dh}" width="${dw}" height="${dh}" rx="2"/>${slats}`;
  }).join("");
  const windows = `<rect x="${x + 14}" y="${y + 14}" width="${w - 28}" height="${Math.max(8, h * 0.12)}" rx="3" class="door" fill-opacity=".35"/>`;
  return `<g class="depot"><rect class="bld" x="${x}" y="${y}" width="${w}" height="${h}" rx="4"/>${windows}${doorsSvg}
    <path class="roof" d="M${x - over} ${y} h${w + over * 2} a6 6 0 0 1 -6 ${roof} H${x - over + 6} a6 6 0 0 1 -6 -${roof}z" transform="translate(0 -${roof})"/></g>`;
}

/** Small architectural facility icon (not a circle): a low building with a door and a roof line. */
export function facility(x: number, y: number, s = 1, cls = "") {
  const w = 34 * s, h = 22 * s;
  return `<g class="facility ${cls}" transform="translate(${x - w / 2} ${y - h})">
    <rect class="bld" width="${w}" height="${h}" rx="${2 * s}"/>
    <path class="roof" d="M${-3 * s} 0 L${w * 0.25} ${-7 * s} L${w * 0.5} 0 L${w * 0.75} ${-7 * s} L${w + 3 * s} 0 Z"/>
    <rect class="door" x="${w * 0.38}" y="${h * 0.42}" width="${w * 0.24}" height="${h * 0.58}" rx="1"/></g>`;
}

/** Cubic road curve between two points. */
export const roadPath = (x1: number, y1: number, x2: number, y2: number, bend = 0.35) => {
  const dx = x2 - x1;
  return `M${x1} ${y1} C${x1 + dx * bend} ${y1}, ${x2 - dx * bend} ${y2}, ${x2} ${y2}`;
};
/** Air arc: a lifted quadratic between two points. */
export const airPath = (x1: number, y1: number, x2: number, y2: number, lift = 0.28) => {
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2 - Math.hypot(x2 - x1, y2 - y1) * lift;
  return `M${x1} ${y1} Q${mx} ${my} ${x2} ${y2}`;
};

/** A parcel icon centred at x, y. */
export function parcel(x: number, y: number, s = 14, cls = "") {
  return `<g class="parcel-icon ${cls}" transform="translate(${x} ${y})"><rect x="${-s / 2}" y="${-s * 0.4}" width="${s}" height="${s * 0.8}" rx="${s * 0.12}" fill="#D9A877" stroke="#8A5E33" stroke-width="1"/><line x1="0" x2="0" y1="${-s * 0.4}" y2="${s * 0.4}" stroke="#F3E2CC" stroke-width="${s * 0.14}"/></g>`;
}

export function droneIcon(x: number, y: number, s = 1, cls = "") {
  return `<g class="drone-icon ${cls}" transform="translate(${x} ${y}) scale(${s})"><path d="M-11 -6 L11 6 M-11 6 L11 -6" stroke="#1756D1" stroke-width="2" stroke-linecap="round"/>${[[-11, -6], [11, -6], [-11, 6], [11, 6]].map(([a, b]) => `<ellipse cx="${a}" cy="${b}" rx="6" ry="2.2" fill="#fff" stroke="#1756D1" stroke-width="1.4"/>`).join("")}<rect x="-5" y="-4" width="10" height="8" rx="3" fill="#1756D1"/></g>`;
}

export function vanIcon(x: number, y: number, s = 1, fill = "#16333D", cls = "") {
  return `<g class="van-icon ${cls}" transform="translate(${x} ${y}) scale(${s})"><path d="M-14 -9 h19 l9 7 v8 h-28z" fill="${fill}" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/><circle cx="-7" cy="7" r="3.2" fill="#16333D" stroke="#fff"/><circle cx="7" cy="7" r="3.2" fill="#16333D" stroke="#fff"/></g>`;
}

export const lockIcon = (x: number, y: number, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})"><rect x="-8" y="-2" width="16" height="13" rx="2.5" fill="#fff" stroke="#16333D" stroke-width="1.6"/><path d="M-5 -2 v-4 a5 5 0 0 1 10 0 v4" fill="none" stroke="#16333D" stroke-width="1.6"/><circle cx="0" cy="4.5" r="1.8" fill="#16333D"/></g>`;
