import { animate, initShell, motionOff, ready, wait } from "../site/shell.ts";
import { airPath, defs, depot, parcel } from "../site/lineart.ts";
import "./home.css";

const R = `${import.meta.env.BASE_URL}assets/renders/`;
type Case = "van" | "courier";
type Layout = "wide" | "tall";

/* ---------- hero entrance: once, about 1.4 s ---------- */
function heroIn() {
  const frame = document.querySelector(".hero-frame")!, lines = document.querySelector(".hero-lines"), copy = document.querySelector(".hero-copy")!;
  if (motionOff() || sessionStorageGet()) return;
  animate(frame, [{ opacity: 0, transform: "translateY(16px)" }, { opacity: 1, transform: "none" }], 500, "cubic-bezier(.16,1,.3,1)");
  if (lines) animate(lines, [{ clipPath: "inset(-60% 0 -60% 100%)" }, { clipPath: "inset(-60% -10% -60% -90%)" }], 700, "cubic-bezier(.65,0,.35,1)", 450);
  animate(copy, [{ opacity: 0.001, transform: "translateY(12px)" }, { opacity: 1, transform: "none" }], 450, "cubic-bezier(.16,1,.3,1)", 950);
}
function sessionStorageGet() { try { const seen = sessionStorage.getItem("cff-hero"); sessionStorage.setItem("cff-hero", "1"); return seen; } catch { return null; } }

/* ---------- the parcel test ---------- */
const L = {
  wide: { w: 800, h: 400, depot: [24, 118, 250, 132], horizon: 250, road: 356, pad: [330, 318], drone: [252, 214, 156, 117], cradle: [330, 286],
    van: [438, 196, 330, 186], win: [472, 238, 160, 54], vanGo: 470, courier: [458, 226, 270, 152], cwin: [490, 262, 96, 40], route: 734 },
  tall: { w: 360, h: 540, depot: [24, 70, 312, 112], horizon: 182, road: 498, pad: [104, 318], drone: [34, 216, 140, 105], cradle: [104, 288],
    van: [112, 336, 244, 138], win: [134, 368, 122, 44], vanGo: 320, courier: [128, 360, 210, 118], cwin: [150, 388, 78, 34], route: 344 },
};

function scene(layout: Layout, kase: Case, total: number) {
  const g = L[layout];
  const [dx, dy, dw, dh] = g.drone, [px, py] = g.pad;
  const slots: string[] = [];
  if (kase === "van") {
    const [x, y, w, h] = g.win, cols = 5, s = Math.min(18, w / 7.2);
    for (let i = 0; i < total; i++) {
      const cx = x + (w / cols) * ((i % cols) + 0.5), cy = y + (h / 2) * (Math.floor(i / cols) + 0.5);
      slots.push(i === total - 1 ? `<g id="pt-slot">${parcel(cx, cy, s, "story")}</g>` : parcel(cx, cy, s));
    }
  }
  const vanG = kase === "van" ? `<g id="pt-van" class="pt-vehicle"><image href="${R}van-side-800.webp" x="${g.van[0]}" y="${g.van[1]}" width="${g.van[2]}" height="${g.van[3]}" preserveAspectRatio="xMidYMax meet"/>
      <rect class="cargo-window" x="${g.win[0]}" y="${g.win[1]}" width="${g.win[2]}" height="${g.win[3]}" rx="8"/>${slots.join("")}</g>` : "";
  const [cx, cy, cw, ch] = g.cwin;
  const courierG = kase === "courier" ? `<path id="pt-route" class="road route" d="M${g.courier[0] + g.courier[2] * 0.92} ${g.road} H${g.route + 60}"/>
      <g id="pt-courier" class="pt-vehicle"><image href="${R}courier-side-800.webp" x="${g.courier[0]}" y="${g.courier[1]}" width="${g.courier[2]}" height="${g.courier[3]}" preserveAspectRatio="xMidYMax meet"/>
      <rect class="cargo-window" x="${cx}" y="${cy}" width="${cw}" height="${ch}" rx="7"/><g id="pt-slot">${parcel(cx + cw / 2, cy + ch / 2, 16, "story")}</g></g>` : "";
  const [sx, sy] = kase === "van" ? (() => { const [x, y, w, h] = g.win; return [x + (w / 5) * 4.5, y + h * 0.75]; })() : [cx + cw / 2, cy + ch / 2];
  return `<svg class="la pt-svg" viewBox="0 0 ${g.w} ${g.h}" data-layout="${layout}">${defs()}
    <rect class="ground" x="0" y="${g.horizon}" width="${g.w}" height="${g.h - g.horizon}"/>
    <line class="horizon" x1="0" x2="${g.w}" y1="${g.horizon}" y2="${g.horizon}"/>
    ${depot(g.depot[0], g.depot[1], g.depot[2], g.depot[3], layout === "wide" ? 3 : 4)}
    <path class="road-soft" d="M0 ${g.road} H${g.w}"/><path class="road" d="M0 ${g.road} H${g.w}"/>
    <ellipse cx="${px}" cy="${py}" rx="${dw * 0.36}" ry="${dw * 0.07}" fill="#fff" stroke="#16333D" stroke-width="1.4"/>
    <ellipse cx="${px}" cy="${py}" rx="${dw * 0.2}" ry="${dw * 0.035}" fill="none" stroke="#1756D1" stroke-width="1.2" stroke-dasharray="4 4"/>
    <path id="pt-air" class="air" d="${airPath(sx, sy, g.cradle[0], g.cradle[1], 0.32)}" opacity="0"/>
    ${courierG}${vanG}
    <g id="pt-drone"><image href="${R}drone-sprite-480.webp" x="${dx}" y="${dy}" width="${dw}" height="${dh}" preserveAspectRatio="xMidYMid meet"/></g>
    <g id="pt-fly" opacity="0">${parcel(0, 0, 16, "story")}</g>
    <g id="pt-cancel" opacity="0"><rect x="${g.courier[0] + 20}" y="${g.courier[1] - 6}" width="150" height="30" rx="15" fill="#FFC4A3"/><text x="${g.courier[0] + 95}" y="${g.courier[1] + 14}" text-anchor="middle">✕ Trip cancelled</text></g>
    <text id="pt-tag" x="${layout === "wide" ? g.van[0] + 40 : g.van[0] + 10}" y="${g.van[1] + 8}" class="label-muted">${kase === "van" ? "Van with today's parcels" : "Courier booked for one parcel"}</text>
    <circle id="pt-start" cx="${sx}" cy="${sy}" r="0"/></svg>`;
}

function initParcelTest() {
  const root = document.querySelector<HTMLElement>(".pt")!;
  const stage = document.getElementById("pt-stage")!;
  const total = Number(document.querySelector('[data-claim^="illustrative:van_parcels_atmos"]')?.textContent ?? 10);
  const feedback = document.getElementById("pt-feedback")!;
  const rows = [...document.querySelectorAll<HTMLElement>("#pt-bill li")];
  const replay = document.getElementById("pt-replay")!;
  const QUESTIONS = {
    van: document.getElementById("pt-question")!.innerHTML,
    courier: "A courier van would set off with just this one urgent parcel. Is it cheaper to fly it?",
  };
  let kase: Case = "van", run = 0, guess: string | null = null;
  const layout = (): Layout => (stage.clientWidth < 560 ? "tall" : "wide");
  let drawn: Layout = layout();

  function reset() {
    run++;
    stage.querySelectorAll("*").forEach((el) => el.getAnimations?.().forEach((a) => a.cancel()));
    drawn = layout();
    stage.innerHTML = scene(drawn, kase, total);
    rows.forEach((r) => r.classList.remove("shown"));
    root.dataset.state = "ready";
  }

  function setCase(next: Case, focus = false) {
    kase = next;
    root.dataset.case = next;
    document.querySelectorAll<HTMLButtonElement>(".pt-tabs [role=tab]").forEach((t) => {
      const on = t.dataset.case === next;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      if (on && focus) t.focus();
    });
    document.getElementById("pt-panel")!.setAttribute("aria-labelledby", `tab-${next}`);
    document.getElementById("pt-question")!.innerHTML = QUESTIONS[next];
    document.querySelectorAll("[data-guess]").forEach((b) => b.setAttribute("aria-pressed", "false"));
    feedback.textContent = "";
    replay.hidden = true;
    guess = null;
    reset();
  }

  async function play(g: string, follow = true) {
    reset();
    const mine = run, alive = () => mine === run;
    guess = g;
    root.dataset.state = "playing";
    // bring the picture into view if the click happened with it off screen
    if (follow) stage.scrollIntoView({ block: "nearest", behavior: motionOff() ? "auto" : "smooth" });
    document.querySelectorAll("[data-guess]").forEach((b) => b.setAttribute("aria-pressed", String((b as HTMLElement).dataset.guess === g)));
    feedback.textContent = kase === "van" ? "Watch: one parcel moves to the drone." : "Watch: the courier trip is called off.";
    const lay = L[drawn];
    const start = stage.querySelector<SVGCircleElement>("#pt-start")!;
    const [sx, sy] = [Number(start.getAttribute("cx")), Number(start.getAttribute("cy"))];
    const [tx, ty] = lay.cradle;
    const fly = stage.querySelector<SVGGElement>("#pt-fly")!, slot = stage.querySelector("#pt-slot")!, air = stage.querySelector("#pt-air")!;
    if (kase === "courier") {
      const route = stage.querySelector<SVGPathElement>("#pt-route")!;
      const len = route.getTotalLength();
      route.style.strokeDasharray = `${len}`;
      await animate(route, [{ strokeDashoffset: "0" }, { strokeDashoffset: `${-len}` }], 600, "cubic-bezier(.65,0,.35,1)");
      if (!alive()) return;
    }
    // the parcel lifts along an arc into the drone's cradle (800 ms)
    animate(air, [{ opacity: 0 }, { opacity: 1 }], 200);
    animate(slot, [{ opacity: 1 }, { opacity: 0 }], 150);
    const lift = Math.hypot(tx - sx, ty - sy) * 0.32;
    const frames = Array.from({ length: 11 }, (_, i) => {
      const t = i / 10, e = t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
      return { transform: `translate(${sx + (tx - sx) * e}px, ${sy + (ty - sy) * e - lift * Math.sin(Math.PI * e) * 0.9}px)`, opacity: 1 };
    });
    await animate(fly, frames, 800, "linear");
    if (!alive()) return;
    animate(air, [{ opacity: 1 }, { opacity: 0 }], 300);
    if (kase === "van") {
      const van = stage.querySelector("#pt-van")!;
      stage.querySelector("#pt-tag")!.textContent = "The van still goes, with the other nine";
      await animate(van, [{ transform: "translateX(0)" }, { transform: `translateX(${lay.vanGo}px)` }], 600, "cubic-bezier(.55,0,.75,.4)");
    } else {
      const courier = stage.querySelector("#pt-courier")!;
      await Promise.all([animate(courier, [{ opacity: 1, filter: "grayscale(0)" }, { opacity: 0.38, filter: "grayscale(1)" }], 600),
        animate(stage.querySelector("#pt-cancel")!, [{ opacity: 0 }, { opacity: 1 }], 400, "ease-out", 200)]);
    }
    if (!alive()) return;
    for (const [i, row] of rows.entries()) {
      if (i) await wait(300);
      if (!alive()) return;
      row.classList.add("shown");
    }
    const answer = kase === "van" ? "road" : "drone";
    feedback.innerHTML = `${g === answer ? "✓ You called it." : "✕ Not this time."} ${answer === "road" ? "Road is cheaper here: the van was going anyway." : "The drone is cheaper here: it replaces a whole trip."}`;
    replay.hidden = false;
    root.dataset.state = "done";
    document.documentElement.dataset.revealed = kase;
    // the loaded drone lifts away
    const drone = stage.querySelector("#pt-drone")!;
    animate(drone, [{ transform: "none" }, { transform: "translateY(-46px)" }], 700, "cubic-bezier(.16,1,.3,1)");
    animate(fly, [{ transform: frames[10].transform }, { transform: `translate(${tx}px, ${ty - 46}px)` }], 700, "cubic-bezier(.16,1,.3,1)");
  }

  document.querySelectorAll<HTMLButtonElement>(".pt-tabs [role=tab]").forEach((t, i, all) => {
    t.addEventListener("click", () => setCase(t.dataset.case as Case));
    t.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      setCase(all[(i + (e.key === "ArrowRight" ? 1 : all.length - 1)) % all.length].dataset.case as Case, true);
    });
  });
  document.querySelectorAll<HTMLButtonElement>("[data-guess]").forEach((b) => b.addEventListener("click", () => play(b.dataset.guess!)));
  replay.addEventListener("click", () => play(guess ?? "road"));
  // redraw for the new shape, and replay the answer if one was showing (rotating a phone must not lose it)
  new ResizeObserver(() => {
    if (!stage.clientWidth || layout() === drawn) return;
    const had = root.dataset.state !== "ready" && guess;
    reset();
    if (had) play(had, false);
  }).observe(stage);
  setCase("van");
}

initShell();
heroIn();
initParcelTest();
ready();
