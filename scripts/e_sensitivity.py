"""Stage E: one-at-a-time simulation sensitivity on road operating rules (class D), which the analytic grid cannot see.

Base cell: 60 parcels a day, observed weather, conservative envelope, no grounding. Every variant re-runs road-only
as well, so each saving is against the road operation with the same rules.
"""
import itertools
import multiprocessing as mp

import numpy as np

from caseforflight import config, runner, verdicts
from caseforflight.checkpoint import ROOT, write_json
from caseforflight.economics import delta_npv, investment

SEEDS, CAPS, POLICIES = range(10), (1, 2), ("P1", "P2", "P3")
INPUTS = {  # name in road.yml sensitivity -> (Road field, plain label)
    "vans": ("vans", "Number of scheduled vans"),
    "capacity": ("capacity", "Parcels a van can carry"),
    "interval_min": ("interval", "Minutes between van departures"),
    "courier_pool": ("couriers", "Couriers available"),
    "dispatch_lag_min": ("lag", "Courier dispatch delay"),
    "urgent_deadline_min": ("urgent_deadline", "Urgent deadline"),
    "abort_recovery_min": ("abort_recovery", "Recovery time after an aborted flight"),
    "congestion_scale": ("congestion_scale", "Traffic congestion"),
}


def variants():
    sweep = config.raw("road")["sensitivity"]
    base = {"vans": 2, "capacity": 30, "interval_min": 60, "courier_pool": 2, "dispatch_lag_min": 15,
            "urgent_deadline_min": 90, "abort_recovery_min": 20, "congestion_scale": 1.0}
    yield "base", "base", {}
    for name, (field, _) in INPUTS.items():
        values = list(sweep[name].values()) if isinstance(sweep[name], dict) else sweep[name]
        for value in values:
            if value != base[name]:
                yield name, value, {field: value}
    yield "empty_departure", "runs_anyway", {"empty_departure": "runs_anyway"}


def run(job):
    arch, overrides, policy, n, seed = job
    unit = dict(archetype=arch, demand=60, weather="observed", envelope="conservative", grounding=0,
                policy=policy, n=n, seed=seed)
    _, result = runner.run_unit(unit, road_overrides=dict(overrides))
    s = result.summary
    return job, (s["operating_cost"], s["on_time_urgent"], s["failed_not_dispatched"])


def main():
    cfg = config.verify_frozen()
    a, rules = config.assumptions(), config.raw("verdicts")
    todo = []
    for arch in config.raw("protocol")["station_for_archetype"]:
        for _, _, overrides in variants():
            key = tuple(sorted(overrides.items()))
            for seed in SEEDS:
                todo.append((arch, key, "P0", 0, seed))
                todo += [(arch, key, p, n, seed) for p, n in itertools.product(POLICIES, CAPS)]
    with mp.get_context("spawn").Pool(8) as pool:
        out = dict(pool.imap_unordered(run, todo, chunksize=4))

    unit, hub = a.base("unit_capex"), a.base("hub_capex")
    opex, r, years = a.base("fixed_opex"), a.base("discount"), int(a.base("horizon"))
    rows = []
    for arch in config.raw("protocol")["station_for_archetype"]:
        for name, value, overrides in variants():
            key = tuple(sorted(overrides.items()))
            road = np.array([out[(arch, key, "P0", 0, s)] for s in SEEDS])
            options = []
            for policy, n in itertools.product(POLICIES, CAPS):
                got = np.array([out[(arch, key, policy, n, s)] for s in SEEDS])
                saving = float((road[:, 0] - got[:, 0]).mean())
                d_urgent = (got[:, 1] - road[:, 1]) * 100
                feasible = bool(d_urgent.mean() - 1.96 * d_urgent.std(ddof=1) / len(d_urgent) ** 0.5
                                >= -rules["des_noninferiority_pp"] and (got[:, 2] - road[:, 2]).mean() <= 0)
                npv = delta_npv(n, investment(n, unit, hub), opex, r, years, [saving] * years)
                options.append({"policy": policy, "n": n, "saving_aed": round(saving, 2),
                                "dnpv": round(npv, 2), "service_feasible": feasible})
            ok = [o for o in options if o["service_feasible"]]
            best = max(ok, key=lambda o: o["dnpv"], default=None)
            decision = verdicts.decide([(o["n"], o["dnpv"], o["service_feasible"]) for o in options])[0]
            rows.append({"archetype": arch, "input": name, "value": value, "decision": decision, "best": best,
                         "road_cost_aed": round(float(road[:, 0].mean()), 2),
                         "road_on_time_urgent": round(float(road[:, 1].mean()), 5),
                         "best_saving_aed": max(o["saving_aed"] for o in options)})
    write_json(ROOT / "results" / "des" / "summary" / "sensitivity_des.json", {
        "config_hash": cfg, "seeds": len(SEEDS), "runs": len(todo), "variants": len(rows),
        "invest_variants": sum(x["decision"] == verdicts.INVEST for x in rows),
        "labels": {k: v[1] for k, v in INPUTS.items()} | {"empty_departure": "Vans run even when empty"},
        "rows": rows})
    for x in rows:
        print(x["archetype"], x["input"], x["value"], x["decision"], x["best_saving_aed"])


if __name__ == "__main__":
    main()
