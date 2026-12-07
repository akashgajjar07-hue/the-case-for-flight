"""Stage E2-E4: paired comparisons, DES verdicts, H3 and H5, analytic-simulation gap."""
import itertools
import json

import numpy as np
import pandas as pd

from caseforflight import config, sensitivity, verdicts
from caseforflight.checkpoint import ROOT, write_json
from caseforflight.economics import delta_npv, investment
from caseforflight.runner import included_years

cfg = config.verify_frozen()
a, proto = config.assumptions(), config.raw("protocol")
rules = config.raw("verdicts")
OUT = ROOT / "results" / "des" / "summary"
runs = pd.read_csv(OUT / "runs.csv")
design = json.loads((OUT / "design.json").read_text())
CAPS = design["executed_capacities"]
BOOT = proto["des"]["bootstrap"]


def ci(values) -> list:
    """Percentile bootstrap 95% CI of the mean over seeds."""
    v = np.asarray(values, float)
    rng = np.random.default_rng(BOOT["seed"])
    means = v[rng.integers(0, len(v), (BOOT["resamples"], len(v)))].mean(axis=1)
    return [float(x) for x in np.percentile(means, [2.5, 97.5])]


def pick(**kw):
    mask = np.ones(len(runs), bool)
    for k, v in kw.items():
        mask &= runs[k].to_numpy() == v
    return runs[mask].set_index("seed").sort_index()


def r2(x, d=4):
    return round(float(x), d)


# ---- cells with paired comparisons against P0 ----
cells = {}
keys = runs[runs.policy != "P0"][["archetype", "demand", "weather", "envelope", "grounding", "policy", "n"]]
for arch, demand, weather, env, grounding, policy, n in keys.drop_duplicates().itertuples(index=False):
    run = pick(archetype=arch, demand=demand, weather=weather, envelope=env, grounding=grounding, policy=policy, n=n)
    base = pick(archetype=arch, demand=demand, policy="P0").loc[run.index]
    saving = base.operating_cost - run.operating_cost
    d_urgent = (run.on_time_urgent - base.on_time_urgent) * 100
    d_failed = run.failed_not_dispatched - base.failed_not_dispatched
    ok = bool(ci(d_urgent)[0] >= -rules["des_noninferiority_pp"] and d_failed.mean() <= 0)
    cells[(arch, demand, weather, env, grounding, policy, n)] = {
        "archetype": arch, "demand": int(demand), "weather": weather, "envelope": env, "grounding": int(grounding),
        "policy": policy, "n": int(n), "seeds": int(len(run)),
        "saving_aed": r2(saving.mean(), 2), "saving_ci": [r2(x, 2) for x in ci(saving)],
        "on_time_urgent": r2(run.on_time_urgent.mean(), 5), "on_time_all": r2(run.on_time_all.mean(), 5),
        "d_urgent_pp": r2(d_urgent.mean()), "d_urgent_pp_ci": [r2(x) for x in ci(d_urgent)],
        "d_failed": r2(d_failed.mean(), 3), "service_feasible": ok,
        "attempts": r2(run.attempts.mean(), 1), "fallbacks": r2(run.fallbacks.mean(), 1),
        "abort_weather": r2(run.abort_weather.mean(), 1),
        "p95_daily_fallback": r2(run.p95_daily_fallback.mean(), 3), "p95_daily_courier": r2(run.p95_daily_courier.mean(), 3),
        "utilisation": r2(run.utilisation.mean(), 5), "failed": r2(run.failed_not_dispatched.mean(), 2),
        "overtime_vehicle_min": r2(run.overtime_vehicle_min.mean(), 1), "emissions_kg": r2(run.emissions_kg.mean(), 1),
        "d_emissions_kg": r2((run.emissions_kg - base.emissions_kg).mean(), 1),
        "late_penalty_aed": r2(run.late_penalty.mean(), 1), "d_late_penalty_aed": r2((run.late_penalty - base.late_penalty).mean(), 1),
    }
baseline = []
for arch, demand in itertools.product(proto["station_for_archetype"], design["demand_levels"]):
    b = pick(archetype=arch, demand=demand, policy="P0")
    baseline.append({"archetype": arch, "demand": demand, "operating_cost_aed": r2(b.operating_cost.mean(), 2),
                     "on_time_urgent": r2(b.on_time_urgent.mean(), 5), "on_time_all": r2(b.on_time_all.mean(), 5),
                     "failed": r2(b.failed_not_dispatched.mean(), 2), "dedicated_trips": r2(b.dedicated_trips.mean(), 1),
                     "batch_departures": r2(b.batch_departures.mean(), 1), "emissions_kg": r2(b.emissions_kg.mean(), 1)})
write_json(OUT / "cells.json", {"cells": list(cells.values()), "baseline": baseline}, indent=None)

# ---- DES verdicts (v1.1 §5.4) ----
LEVELS = range(3)
groups = []
group_sets = [("conservative", 0)] + [(s["envelope"], s["grounding_days"]) for s in proto["des"]["extra_sets"]]
for (arch, (env, grounding)) in itertools.product(proto["station_for_archetype"], group_sets):
    decisions = {p: [] for p in ["best", *proto["des"]["policies"]]}
    invest_by = {"demand": {}, "capex": {}, "fixed_opex": {}, "discount": {}, "horizon": {}}
    base_case = None
    for demand, ic, io, ir, it in itertools.product(design["demand_levels"], LEVELS, LEVELS, LEVELS, LEVELS):
        unit, hub = a.values("unit_capex")[ic], a.values("hub_capex")[ic]
        opex, r, T = a.values("fixed_opex")[io], a.values("discount")[ir], int(a.values("horizon")[it])
        options = {}
        for policy, n in itertools.product(proto["des"]["policies"], CAPS):
            cell = cells[(arch, demand, "observed", env, grounding, policy, n)]
            steady = cells[(arch, demand, "observed", env, 0, policy, n)] if grounding else cell
            years = [cell["saving_aed"]] + [steady["saving_aed"]] * (T - 1)
            npv = delta_npv(n, investment(n, unit, hub), opex, r, T, years)
            options[(policy, n)] = (n, npv, cell["service_feasible"])
        for policy in proto["des"]["policies"]:
            decisions[policy].append(verdicts.decide([options[(policy, n)] for n in CAPS])[0])
        code, n = verdicts.decide(options.values())
        decisions["best"].append(code)
        for name, value in (("demand", demand), ("capex", config.LEVELS[ic]), ("fixed_opex", opex), ("discount", r), ("horizon", T)):
            t = invest_by[name].setdefault(str(value), [0, 0])
            t[0] += code == verdicts.INVEST
            t[1] += 1
        if (demand, ic, io, ir, it) == (60, 1, 1, 1, 1):
            best = max(((k, v) for k, v in options.items() if v[2]), key=lambda kv: kv[1][1], default=None)
            base_case = {"demand": 60, "decision": code, "n": n,
                         "best_option": None if best is None else {"policy": best[0][0], "n": best[0][1], "dnpv": r2(best[1][1], 2)}}
    count = lambda p, c: decisions[p].count(c)
    groups.append({
        "archetype": arch, "envelope": env, "grounding_days": grounding, "combinations": len(decisions["best"]),
        "verdict": verdicts.group_verdict(decisions["best"]),
        "invest": count("best", verdicts.INVEST), "no_gain": count("best", verdicts.NO_GAIN),
        "no_feasible": count("best", verdicts.NO_FEASIBLE),
        "by_policy": {p: {"verdict": verdicts.group_verdict(decisions[p]), "invest": count(p, verdicts.INVEST)} for p in proto["des"]["policies"]},
        "invest_share_by_input": {k: {v: r2(t[0] / t[1]) for v, t in d.items()} for k, d in invest_by.items()},
        "base_case": base_case})
write_json(OUT / "verdicts.json", groups)

# ---- H3 and H5 (pre-registered rules) ----
h3_cells = []
for arch, demand, policy, n in itertools.product(proto["station_for_archetype"], design["demand_levels"], ("P2", "P3"), CAPS):
    obs = pick(archetype=arch, demand=demand, weather="observed", envelope="conservative", grounding=0, policy=policy, n=n)
    per = pick(archetype=arch, demand=demand, weather="permuted", envelope="conservative", grounding=0, policy=policy, n=n).loc[obs.index]
    row = {"archetype": arch, "demand": demand, "policy": policy, "n": n}
    for key, col in (("fallback", "p95_daily_fallback"), ("courier", "p95_daily_courier")):
        diff = obs[col] - per[col]
        row[key] = {"observed": r2(obs[col].mean()), "permuted": r2(per[col].mean()), "diff": r2(diff.mean()), "ci": [r2(x) for x in ci(diff)]}
    h3_cells.append(row)


def h3_status(key):
    above = sum(c[key]["ci"][0] > 0 for c in h3_cells)
    below = sum(c[key]["ci"][1] < 0 for c in h3_cells)
    total = len(h3_cells)
    status = "supported" if above > total / 2 else "not supported" if below > total / 2 else "inconclusive"
    return {"status": status, "cells": total, "ci_above_zero": above, "ci_below_zero": below,
            "ci_includes_zero": total - above - below, "mean_diff": r2(np.mean([c[key]["diff"] for c in h3_cells]))}


h5_cells = []
for arch, demand, n in itertools.product(proto["station_for_archetype"], design["demand_levels"], CAPS):
    get = lambda p: pick(archetype=arch, demand=demand, weather="observed", envelope="conservative", grounding=0, policy=p, n=n)
    p1, p2, p3 = get("P1"), get("P2"), get("P3")
    cost12, svc12 = p2.operating_cost - p1.operating_cost, (p2.on_time_all - p1.on_time_all) * 100
    cost23, svc23 = p2.operating_cost - p3.operating_cost, (p2.on_time_all - p3.on_time_all) * 100
    h5_cells.append({"archetype": arch, "demand": demand, "n": n,
                     "p2_minus_p1_cost": r2(cost12.mean(), 1), "p2_minus_p1_cost_ci": [r2(x, 1) for x in ci(cost12)],
                     "p2_minus_p1_ontime_pp": r2(svc12.mean()), "p2_minus_p1_ontime_ci": [r2(x) for x in ci(svc12)],
                     "holds": bool(ci(cost12)[1] < 0 and ci(svc12)[0] >= -1.0),
                     "p2_minus_p3_cost": r2(cost23.mean(), 1), "p2_minus_p3_cost_ci": [r2(x, 1) for x in ci(cost23)],
                     "p2_minus_p3_ontime_pp": r2(svc23.mean())})
holds = sum(c["holds"] for c in h5_cells)
hyp = {
    "H3": {**h3_status("fallback"), "secondary_courier_trips": h3_status("courier"), "detail": h3_cells},
    "H5": {"status": "supported" if holds == len(h5_cells) else "not supported" if holds == 0 else "mixed",
           "cells": len(h5_cells), "cells_holding": holds,
           "p2_cheaper_than_p3": sum(c["p2_minus_p3_cost_ci"][1] < 0 for c in h5_cells),
           "p3_cheaper_than_p2": sum(c["p2_minus_p3_cost_ci"][0] > 0 for c in h5_cells),
           "detail": h5_cells},
}
write_json(OUT / "hypotheses_des.json", hyp)

# ---- analytic vs simulation gap (same inputs, urgent-only policy) ----
gap = []
base = sensitivity.base_params()
years = {k: tuple(v) for k, v in included_years().items()}
for arch, demand, n in itertools.product(proto["station_for_archetype"], design["demand_levels"], CAPS):
    station = proto["station_for_archetype"][arch]
    pt = sensitivity.point(arch, {**base, "eligible_per_day": demand}, station, years[station])
    cap = n * pt["h_fly"] * 60 / pt["tau"]
    requested = demand * proto["des"]["urgent_share"] * 365 * pt["w"] * pt["s"]
    attempts = min(requested, cap)
    sim = cells[(arch, demand, "observed", "conservative", 0, "P3", n)]
    analytic_saving = attempts * pt["g"]
    # decomposition: volume difference at the analytic margin, then the remaining per-attempt difference
    volume = (attempts - sim["attempts"]) * pt["g"]
    gap.append({"archetype": arch, "demand": demand, "n": n, "analytic_saving_aed": r2(analytic_saving, 2),
                "simulated_saving_aed": sim["saving_aed"], "gap_aed": r2(analytic_saving - sim["saving_aed"], 2),
                "analytic_attempts": r2(attempts, 1), "simulated_attempts": sim["attempts"],
                "gap_from_attempt_volume_aed": r2(volume, 2),
                "gap_from_per_attempt_value_aed": r2(analytic_saving - sim["saving_aed"] - volume, 2),
                "weather_aborts": sim["abort_weather"]})
write_json(OUT / "gap.json", gap)

for g in groups:
    print(g["archetype"], g["envelope"], g["grounding_days"], g["verdict"], g["invest"], g["no_gain"], g["no_feasible"], g["base_case"])
print("H3", {k: v for k, v in hyp["H3"].items() if k != "detail"})
print("H5", {k: v for k, v in hyp["H5"].items() if k != "detail"})
