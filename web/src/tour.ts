import { $, reducedMotion } from "./dom.ts";

const STEPS: [string, string][] = [
  ["#parcel", "Start with the trap. Send a parcel from the van by drone and see how little the receipt changes."],
  ["#invest", "Describe your business. The verdict covers every tested value of what you left unknown, and it can say no."],
  ["#changes", "See which single fact could flip your answer. That is what to find out before spending."],
  ["#sky", "Weather closes in blocks, not at random. Press the shuffle button to see the difference."],
  ["#fleet", "More drones add cost faster than they add value. Compare each fleet with road only."],
  ["#replay", "Pick a parcel and read why it travelled the way it did."],
  ["#evidence", "Finally, the list of facts that would turn this screen into a real business case."],
];

export function initTour() {
  let step = 0;
  let box: HTMLElement | null = null;
  const trigger = $<HTMLButtonElement>("#tour-start");
  const clear = () => document.querySelector(".tour-focus")?.classList.remove("tour-focus");
  const end = () => { clear(); box?.remove(); box = null; trigger.focus({ preventScroll: true }); };
  const show = () => {
    clear();
    const [sel, text] = STEPS[step];
    const section = $(sel);
    section.classList.add("tour-focus");
    section.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
    box!.innerHTML = `<p><b data-noclaim="id">${step + 1} / ${STEPS.length}</b> · ${text}</p>
      <div class="actions" style="margin:0"><button type="button" class="button small" data-go="next">${step === STEPS.length - 1 ? "Finish" : "Next"}</button>
      ${step ? '<button type="button" class="button small ghost" data-go="back">Back</button>' : ""}
      <button type="button" class="button small ghost" data-go="end">End tour</button></div>`;
    box!.querySelector<HTMLButtonElement>('[data-go="next"]')!.focus({ preventScroll: true });
  };
  trigger.addEventListener("click", () => {
    if (box) return;
    step = 0;
    box = document.createElement("div");
    box.className = "tour";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-label", "Guided tour");
    box.addEventListener("click", (e) => {
      const go = (e.target as Element).closest<HTMLElement>("[data-go]")?.dataset.go;
      if (go === "end" || (go === "next" && step === STEPS.length - 1)) return end();
      if (go === "next") step++;
      else if (go === "back") step--;
      else return;
      show();
    });
    box.addEventListener("keydown", (e) => { if (e.key === "Escape") end(); });
    document.body.append(box);
    show();
  });
}
