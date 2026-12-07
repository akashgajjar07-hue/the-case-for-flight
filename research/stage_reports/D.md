# Stage D: discrete-event simulation and pilot

Plan: build the engine, policies, demand and ledgers; reconcile with the analytic engine; run a 7-day pilot;
hand-check shipments; project compute.

## Gate evidence
- F18 reconciliation: 3,192 attempts, 266 fallbacks, 2,926 completions, saving AED 118,104.00, equal to the analytic value.
- Tests pass for conservation, resource non-overlap, release after turnaround, no free drain, grounding,
  persistence leakage, fairness, zero-drone ledger identity, reproducibility and cost-line uniqueness.
- Pilot: dispersed industrial, 7 days, one drone, four policies, three seeds; 20 shipments per policy checked.
- The first pilot showed later parcels breaking an already-promised van delivery. The road baseline rule was
  tightened (a parcel may join a departure only if every on-time promise on it survives) and the pilot re-run:
  no rule-check problems remain. This was done before any main simulation result.
- Compute projection: D_compute_projection.md.
