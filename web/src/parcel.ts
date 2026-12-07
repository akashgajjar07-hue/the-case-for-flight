import { $, $$, badge, esc } from "./dom.ts";
import { format } from "./format.ts";
import { ledger, type Rates } from "./ledger.ts";

export const RATES: Rates = { batch: 60, handling: 2, dedicated: 60, attempt: 18, pFallback: 1 / 12 };
const ill = (id: string, value: number) => `<span class="num" data-claim="illustrative:${id}|aed">${format(value, "aed")}</span>`;

export function initParcel() {
  const root = $("#parcel-game");
  const van = [false, false, false, false, false, false];
  const urgent = [false, false];
  let runsAnyway = false;
  let focus = "";

  root.innerHTML = `<div class="game" data-badge="illustration">
    <div>
      <p>${badge("illustration")}</p>
      <p>In this example a van run costs ${ill("batch_cost", 60)} plus ${ill("handling", 2)} per parcel. A courier trip costs ${ill("dedicated", 60)}. A drone attempt costs ${ill("attempt", 18)}; one in twelve fails and needs that courier, so each attempt costs ${ill("drone_expected", 23)} on average.</p>
      <div class="lane"><h3>On the scheduled van</h3><div class="parcels" id="p-van"></div></div>
      <div class="lane"><h3>Urgent, and too late for the van</h3><div class="parcels" id="p-urgent"></div></div>
      <div class="lane"><h3>Sent by drone</h3><div class="parcels" id="p-air"></div></div>
      <label class="check"><input type="checkbox" id="runs-anyway"> The van drives its round even when empty</label>
      <p class="actions"><button type="button" class="button small ghost" id="p-all">Fly everything</button><button type="button" class="button small ghost" id="p-only">Fly only the urgent two</button><button type="button" class="button small ghost" id="p-reset">Reset</button></p>
    </div>
    <p class="pin" aria-hidden="true" id="p-pin"></p>
    <div class="panel receipt" aria-live="polite"><div id="p-receipt"></div></div>
  </div>`;

  const parcel = (kind: "van" | "urgent", i: number, flying: boolean) =>
    `<button type="button" class="parcel ${kind === "urgent" ? "urgent" : ""} ${flying ? "flying" : ""}" data-kind="${kind}" data-i="${i}"
      title="${flying ? "Bring back to road" : "Send by drone"}">
      <span>${esc(kind === "urgent" ? "Urgent " + "AB"[i] : "Box " + "ABCDEF"[i])}</span><span>${flying ? "↓ road" : "↑ fly"}</span></button>`;

  const aed = (v: number) => `<span data-noclaim="illustration">${format(v, "aed")}</span>`;

  function render() {
    $("#p-van").innerHTML = van.map((f, i) => (f ? "" : parcel("van", i, false))).join("");
    $("#p-urgent").innerHTML = urgent.map((f, i) => (f ? "" : parcel("urgent", i, false))).join("");
    $("#p-air").innerHTML = van.map((f, i) => (f ? parcel("van", i, true) : "")).join("") + urgent.map((f, i) => (f ? parcel("urgent", i, true) : "")).join("");
    const vanFlown = van.filter(Boolean).length, urgentFlown = urgent.filter(Boolean).length;
    const l = ledger(RATES, { vanTotal: van.length, vanFlown, urgentTotal: urgent.length, urgentFlown, runsAnyway });
    let why = "Nothing is flying yet. This is the road-only cost.";
    if (vanFlown + urgentFlown > 0) {
      if (l.cancelled) why = "The van round is cancelled, so its whole departure cost is finally avoided.";
      else if (vanFlown && !urgentFlown) why = "The van still drives its round. Each parcel you took off it saved only its handling.";
      else if (urgentFlown && !vanFlown) why = "Each urgent parcel replaces a whole courier trip. This is where flying can pay.";
      else why = "Urgent parcels replace courier trips; parcels pulled off the van save only their handling.";
    }
    const word = l.saving > 0.5 ? "saved against road" : l.saving < -0.5 ? "lost against road" : "difference from road";
    $("#p-receipt").innerHTML = `<h3>The honest receipt</h3>
      <table><tbody>
        <tr><th scope="row">Van departure${l.cancelled ? " (cancelled)" : ""}</th><td>${aed(l.departure)}</td></tr>
        <tr><th scope="row">Van handling</th><td>${aed(l.handling)}</td></tr>
        <tr><th scope="row">Courier trips</th><td>${aed(l.courier)}</td></tr>
        <tr><th scope="row">Drone attempts</th><td>${aed(l.drone)}</td></tr>
        <tr><th scope="row">Expected fallbacks</th><td>${aed(l.fallback)}</td></tr>
        <tr class="total"><th scope="row">Cost now</th><td>${aed(l.now)}</td></tr>
        <tr><th scope="row">Road only</th><td>${aed(l.baseline)}</td></tr>
      </tbody></table>
      <p class="saving ${l.saving > 0.5 ? "gain" : l.saving < -0.5 ? "loss" : ""}">${aed(l.saving)}</p>
      <p class="note">${word}</p><p class="takeaway-line">${why}</p>`;
    $("#p-pin").innerHTML = `<span data-noclaim="illustration">${format(l.saving, "aed")}</span> ${word}`;
    $$<HTMLButtonElement>(".parcel", root).forEach((b) => b.addEventListener("click", () => {
      const list = b.dataset.kind === "van" ? van : urgent;
      list[Number(b.dataset.i)] = !list[Number(b.dataset.i)];
      focus = `[data-kind="${b.dataset.kind}"][data-i="${b.dataset.i}"]`;
      render();
    }));
    if (focus) { $<HTMLButtonElement>(focus, root)?.focus({ preventScroll: true }); focus = ""; }
  }

  const set = (v: boolean, u: boolean) => { van.fill(v); urgent.fill(u); render(); };
  $("#p-all").addEventListener("click", () => set(true, true));
  $("#p-only").addEventListener("click", () => set(false, true));
  $("#p-reset").addEventListener("click", () => set(false, false));
  $<HTMLInputElement>("#runs-anyway").addEventListener("change", (e) => { runsAnyway = (e.target as HTMLInputElement).checked; render(); });
  render();
}
