import { $, load, num } from "./dom.ts";

export async function initChecklist() {
  const method = await load("method.json");
  const km = method.lanes.archetypes.dispersed_industrial.drone_km.median;
  const items: [string, string, string][] = [
    ["Your parcel log: weight, size, ready time, deadline, destination", "How many light, urgent parcels there really are changes the verdict more than anything else tested.", "Dispatch or warehouse system owner"],
    ["What a courier trip and a van round actually cost you", "A drone earns money only by removing road trips. Their price sets what each flight is worth.", "Finance and transport contracts"],
    ["Whether a van round can be cancelled, or runs anyway", "Parcels lifted off a round that still drives save only their handling.", "Operations manager"],
    ["Written quotes: aircraft, ground station, yearly fixed cost, price per flight", "These were assumed. The yearly fixed cost can swallow the whole saving.", "Drone operators and suppliers"],
    ["The aircraft's real limits: heat, wind, visibility, range, payload", `Weather limits here are research assumptions, and range was not modelled although the typical industrial drone leg is about ${num("method.json", ["lanes", "archetypes", "dispersed_industrial", "drone_km", "median"], km, "int")} km each way.`, "Manufacturer and operator"],
    ["Authorisation to fly this service", "Status is Unknown. A suspension was published in early 2026 and no official lifting instrument was located.", "GCAA and qualified legal advice"],
    ["A safety assessment of the sites and what lies between them", "Safety was not assessed at all. No figure on this page speaks to it.", "Qualified aviation safety specialists"],
  ];
  $("#evidence-list").innerHTML = `<ul class="checklist">${items.map(([what, why, who]) => `<li><h3>${what}</h3><p>${why}</p><p class="note"><b>Who has it:</b> ${who}</p></li>`).join("")}</ul>`;
}
