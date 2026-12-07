/** Lookup of precomputed scenario cells. Nothing is computed that was not in the grid. */
export const VERDICTS = ["ROAD_WINS", "INFEASIBLE_SERVICE", "INSUFFICIENT_EVIDENCE", "CONDITIONALLY_POSITIVE"] as const;
export type Verdict = (typeof VERDICTS)[number];
export interface Selection { archetype: string; envelope: string; grounding: number; ed: number; urgent: number; road: number; opex: number }

export const keyOf = (s: Selection) => [s.archetype, s.envelope, s.grounding, s.ed, s.urgent, s.road, s.opex].join("|");

export function indexRows(rows: unknown[][]): Map<string, number> {
  return new Map(rows.map((r, i) => [r.slice(0, 7).join("|"), i]));
}

export function lookup(index: Map<string, number>, s: Selection): number {
  const i = index.get(keyOf(s));
  if (i === undefined) throw new Error(`combination was not computed: ${keyOf(s)}`);
  return i;
}

/** Simulated results may only be shown for fleets that were actually run. */
export function simulatedAllowed(n: number, executed: number[]): boolean {
  return n === 0 || executed.includes(n);
}
