import type { Selection } from "./decide.ts";

export const selection: Selection = { archetype: "dispersed_industrial", envelope: "conservative", grounding: 0, ed: 3, urgent: 1, road: 1, opex: 1 };
const listeners: (() => void)[] = [];
export const onSelection = (fn: () => void) => listeners.push(fn);
export function select(patch: Partial<Selection>) { Object.assign(selection, patch); listeners.forEach((fn) => fn()); }

export const ARCH: Record<string, string> = { compact_urban: "Compact urban", dispersed_industrial: "Dispersed industrial" };
export const STATION: Record<string, string> = { compact_urban: "OMAA", dispersed_industrial: "OMAL" };
export const STATION_NAME: Record<string, string> = { OMAA: "Abu Dhabi airport (OMAA)", OMAL: "Al Ain airport (OMAL)" };
export const ENVELOPE: Record<string, string> = { conservative: "Cautious", permissive: "Tolerant" };
export const VERDICT_WORD: Record<string, string> = { ROAD_WINS: "Road wins", INFEASIBLE_SERVICE: "Infeasible service", INSUFFICIENT_EVIDENCE: "Insufficient evidence", CONDITIONALLY_POSITIVE: "Conditionally positive" };
export const VERDICT_ICON: Record<string, string> = { ROAD_WINS: "✕", INFEASIBLE_SERVICE: "⊘", INSUFFICIENT_EVIDENCE: "?", CONDITIONALLY_POSITIVE: "✓" };
export const INPUT_LABEL: Record<string, string> = { eligible_per_day: "Parcels per day", urgent_share: "Urgent share", road_rate: "Road cost", fixed_opex: "Drone fixed cost per year", capex: "Aircraft and hub price", c_d: "Cost per drone attempt", p_fb: "How often a flight falls back", discount: "Cost of capital", horizon: "Years of operation", grounding_days: "Length of a grounding", envelope: "Weather the aircraft tolerates" };
