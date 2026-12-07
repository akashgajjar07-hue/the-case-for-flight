"""Gate 1: do the two displayed comparisons (H4, H5) and the closed-form verdicts depend on the courier convention?

H5: rerun only the affected cells (cost-aware and urgent-only, 18 cases, 50 seeds). H4 and the closed-form group
verdicts: re-evaluate the grid arithmetic with the alternative courier cost. Writes only under private/atmosphere/gate1/.
"""
import itertools
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from caseforflight import config, grid
from caseforflight.checkpoint import ROOT, write_json
from caseforflight.runner import run_unit

proto, a = config.raw("protocol"), config.assumptions()
OUT = ROOT / "private" / "atmosphere" / "gate1"
design = json.loads((ROOT / "results" / "des" / "summary" / "design.json").read_text())
BOOT = proto["des"]["bootstrap"]


def ci(v):
    v = np.asarray(v, float)
    rng = np.random.default_rng(BOOT["seed"])
    return np.percentile(v[rng.integers(0, len(v), (BOOT["resamples"], len(v)))].mean(axis=1), [2.5, 97.5])


def one(task):
    unit, extra = task
    _, r = run_unit(unit, param_overrides={"courier_extra_min": extra})
    return {**unit, "extra": extra, "cost": r.summary["operating_cost"]}


def grid_with(extra):
    original = grid.lane_quantities

    def patched(net, road, c_time, c_km, share, detour, speed, turnaround):
        s, avoided, tau = original(net, road, c_time, c_km, share, detour, speed, turnaround)
        return s, avoided + extra / 60.0 * c_time, tau

    alt = OUT / f"grid_alt_{extra}"
    source = (ROOT / "scripts" / "c_run_grid.py").read_text()
    source = source.replace('ROOT / "results" / "grid"', f'Path({str(alt)!r})')
    source = source.replace('ROOT / "results" / "sensitivity"', f'Path({str(alt / "sensitivity")!r})')
    source = source.replace("registry = Registry()",
                            "registry = type('Skip', (), {'valid': lambda *a: True, 'record': lambda *a, **k: None})()")
    assert 'ROOT / "results" / "grid"' not in source and "Registry()" not in source
    grid.lane_quantities = patched
    try:
        exec(compile("from pathlib import Path\n" + source, "c_run_grid_alt", "exec"), {"__name__": "alt"})
    finally:
        grid.lane_quantities = original
    groups = json.loads((alt / "summary" / "groups.json").read_text())
    h4 = json.loads((alt / "summary" / "hypotheses_analytic.json").read_text())["H4"]
    return {"verdicts": sorted({g["verdict"] for g in groups}), "H4": {k: h4[k] for k in
            ("marginal_rows", "reversed_rows", "reversed_share", "status")}}


if __name__ == "__main__":
    out = {"grid": {extra: grid_with(extra) for extra in (0, 5, 20)}, "H5": {}}
    units = [dict(archetype=x, demand=d, weather="observed", envelope="conservative", grounding=0, policy=p, n=n, seed=s)
             for x, d, n, p, s in itertools.product(proto["station_for_archetype"], design["demand_levels"],
                                                    design["executed_capacities"], ("P2", "P3"), range(design["seeds"]))]
    with ProcessPoolExecutor(8) as pool:
        rows = pd.DataFrame(pool.map(one, [(u, e) for u in units for e in (0, 5, 20)], chunksize=4))
    for extra, g in rows.groupby("extra"):
        wide = g.pivot_table(index=["archetype", "demand", "n", "seed"], columns="policy", values="cost")
        diff = wide.P2 - wide.P3
        cis = [ci(v) for _, v in diff.groupby(level=[0, 1, 2])]
        out["H5"][int(extra)] = {"cases": len(cis), "urgent_only_cheaper": int(sum(c[0] > 0 for c in cis)),
                                 "cost_aware_cheaper": int(sum(c[1] < 0 for c in cis))}
    write_json(OUT / "propagate.json", out)
    print(json.dumps(out, indent=1))
