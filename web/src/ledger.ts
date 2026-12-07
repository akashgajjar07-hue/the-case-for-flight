/** The parcel example (spec §5.1-5.2). Pure arithmetic, unit-tested against fixtures F3, F5 and F6. */
export interface Rates { batch: number; handling: number; dedicated: number; attempt: number; pFallback: number }
export interface Load { vanTotal: number; vanFlown: number; urgentTotal: number; urgentFlown: number; runsAnyway: boolean }

export function ledger(r: Rates, l: Load) {
  const onVan = l.vanTotal - l.vanFlown;
  const baselineVan = l.vanTotal > 0 ? r.batch + l.vanTotal * r.handling : 0;
  const baselineCourier = l.urgentTotal * r.dedicated;
  const departureRuns = onVan > 0 || (l.runsAnyway && l.vanTotal > 0);
  const departure = departureRuns ? r.batch : 0;
  const handling = onVan * r.handling;
  const courier = (l.urgentTotal - l.urgentFlown) * r.dedicated;
  const flown = l.vanFlown + l.urgentFlown;
  const drone = flown * r.attempt;
  const fallback = flown * r.pFallback * r.dedicated;
  const baseline = baselineVan + baselineCourier;
  const now = departure + handling + courier + drone + fallback;
  return { baseline, now, departure, handling, courier, drone, fallback, saving: baseline - now, cancelled: !departureRuns };
}
