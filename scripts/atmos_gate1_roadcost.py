"""Gate 1: how much do results depend on whether courier waiting and handover time is charged?

Baseline convention (specification v0.3, 5.6): a courier trip costs driving time plus distance.
Alternatives tested here: also charge handover (5 min), or dispatch lag plus handover (20 min).
For drone-first and urgent-only the dispatch decisions ignore cost, so existing runs can be repriced exactly.
Writes only under private/atmosphere/gate1/. The published baseline is not touched.
"""
import itertools
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from caseforflight import config, verdicts
from caseforflight.checkpoint import ROOT, write_json
from caseforflight.economics import delta_npv, investment
from caseforflight.runner import run_unit

a, proto, rules = config.assumptions(), config.raw("protocol"), config.raw("verdicts")
OUT = ROOT / "private" / "atmosphere" / "gate1"
runs = pd.read_csv(ROOT / "results" / "des" / "summary" / "runs.csv")
design = json.loads((ROOT / "results" / "des" / "summary" / "design.json").read_text())
CAPS, BOOT, C_TIME = design["executed_capacities"], proto["des"]["bootstrap"], a.base("c_time")
VARIANTS = {"baseline": 0, "handover": 5, "lag_and_handover": 20}
KEY = ["archetype", "demand", "weather", "envelope", "grounding", "policy", "n", "seed"]


def ci_low(values):
    v = np.asarray(values, float)
    rng = np.random.default_rng(BOOT["seed"])
    return float(np.percentile(v[rng.integers(0, len(v), (BOOT["resamples"], len(v)))].mean(axis=1), 2.5))


def repriced(extra):
    cost = runs.operating_cost + (runs.dedicated_trips + runs.fallbacks) * extra / 60 * C_TIME
    return runs.assign(operating_cost=cost)


def verdicts_for(table, policies):
    groups = []
    sets = [("conservative", 0)] + [(s["envelope"], s["grounding_days"]) for s in proto["des"]["extra_sets"]]
    pick = {k: g.set_index("seed").sort_index() for k, g in
            table.groupby(["archetype", "demand", "weather", "envelope", "grounding", "policy", "n"])}
    base = {k: g.set_index("seed").sort_index() for k, g in table[table.policy == "P0"].groupby(["archetype", "demand"])}
    for arch, (env, g) in itertools.product(proto["station_for_archetype"], sets):
        cell = {}
        for demand, policy, n, gd in itertools.product(design["demand_levels"], policies, CAPS, {g, 0}):
            run = pick[(arch, demand, "observed", env, gd, policy, n)]
            b = base[(arch, demand)].loc[run.index]
            ok = ci_low((run.on_time_urgent - b.on_time_urgent) * 100) >= -rules["des_noninferiority_pp"] \
                and (run.failed_not_dispatched - b.failed_not_dispatched).mean() <= 0
            cell[(demand, policy, n, gd)] = (float((b.operating_cost - run.operating_cost).mean()), bool(ok))
        codes, base_case = [], None
        for demand, ic, io, ir, it in itertools.product(design["demand_levels"], *[range(3)] * 4):
            unit, hub = a.values("unit_capex")[ic], a.values("hub_capex")[ic]
            opex, r, T = a.values("fixed_opex")[io], a.values("discount")[ir], int(a.values("horizon")[it])
            options = []
            for policy, n in itertools.product(policies, CAPS):
                saving, ok = cell[(demand, policy, n, g)]
                years = [saving] + [cell[(demand, policy, n, 0)][0]] * (T - 1)
                options.append((n, delta_npv(n, investment(n, unit, hub), opex, r, T, years), ok))
            code = verdicts.decide(options)[0]
            codes.append(code)
            if (demand, ic, io, ir, it) == (60, 1, 1, 1, 1):
                feasible = [v for _, v, ok in options if ok]
                base_case = {"decision": code, "best_dnpv": round(max(feasible), 2) if feasible else None}
        groups.append({"archetype": arch, "envelope": env, "grounding": g, "verdict": verdicts.group_verdict(codes),
                       "invest": codes.count(verdicts.INVEST), "combinations": len(codes), "base_case": base_case})
    return groups


def pilot(task):
    unit, extra = task
    _, result = run_unit(unit, param_overrides={"courier_extra_min": extra} if extra else None)
    s = result.summary
    return {**unit, "extra": extra, "operating_cost": s["operating_cost"], "on_time_urgent": s["on_time_urgent"],
            "dedicated_trips": s["dedicated_trips"], "fallbacks": s["fallbacks"], "attempts": s["attempts"]}


if __name__ == "__main__":
    out = {"c_time": C_TIME, "variants_extra_minutes": VARIANTS}
    out["des_exact_reprice_P1_P3"] = {name: verdicts_for(repriced(x), ["P1", "P3"]) for name, x in VARIANTS.items()}

    # paired pilot: all four policies, conservative limits, observed weather, no grounding, 10 seeds, middle fleet
    units = [dict(archetype=arch, demand=d, weather="observed", envelope="conservative", grounding=0,
                  policy=p, n=0 if p == "P0" else 2, seed=s)
             for arch, d, p, s in itertools.product(proto["station_for_archetype"], design["demand_levels"],
                                                    ["P0", "P1", "P2", "P3"], range(10))]
    with ProcessPoolExecutor(8) as pool:
        rows = pd.DataFrame(pool.map(pilot, [(u, x) for u in units for x in VARIANTS.values()]))
    # the repricing must equal the engine for the cost-blind policies, and the baseline must reproduce runs.csv
    merged = rows.merge(runs[KEY + ["operating_cost", "dedicated_trips", "fallbacks"]], on=KEY, suffixes=("", "_old"))
    blind = merged[merged.policy != "P2"]
    expected = blind.operating_cost_old + (blind.dedicated_trips_old + blind.fallbacks_old) * blind.extra / 60 * C_TIME
    out["check_repricing_max_abs_error"] = float((blind.operating_cost - expected).abs().max())
    out["check_rows"] = int(len(blind))
    table = []
    for (arch, d, p), g in rows[rows.policy != "P0"].groupby(["archetype", "demand", "policy"]):
        entry = {"archetype": arch, "demand": int(d), "policy": p}
        for name, x in VARIANTS.items():
            run = g[g.extra == x].set_index("seed")
            road = rows[(rows.archetype == arch) & (rows.demand == d) & (rows.policy == "P0") & (rows.extra == x)].set_index("seed")
            entry[name] = {"annual_saving": round(float((road.operating_cost - run.operating_cost).mean())),
                           "attempts": round(float(run.attempts.mean())),
                           "courier_trips": round(float((run.dedicated_trips + run.fallbacks).mean()))}
        table.append(entry)
    out["pilot_n2"] = table
    write_json(OUT / "roadcost.json", out)
    for name, groups in out["des_exact_reprice_P1_P3"].items():
        print(name)
        for g in groups:
            print("  ", g["archetype"][:7], g["envelope"][:4], g["grounding"], g["verdict"], g["invest"], g["base_case"])
    print("repricing check", out["check_repricing_max_abs_error"], out["check_rows"])
    for e in table:
        print(e["archetype"][:7], e["demand"], e["policy"], [(e[n]["annual_saving"], e[n]["attempts"]) for n in VARIANTS])
