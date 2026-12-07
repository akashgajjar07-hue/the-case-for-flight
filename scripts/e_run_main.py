"""Stage E1: execute the chosen design in parallel, resumable by unit."""
import itertools
import json
import multiprocessing as mp
import sys
import time

import pandas as pd

from caseforflight import config, runner
from caseforflight.checkpoint import Registry, ROOT, atomic_write, code_version, sha256_file, unit_id, write_json

CODE = ("engine", "demand", "policies", "resources", "costs", "lanes", "calendars", "availability", "runner")


def units_for(seeds, capacities):
    proto = config.raw("protocol")["des"]
    sets = [("observed", "conservative", 0), ("permuted", "conservative", 0)]
    sets += [("observed", s["envelope"], s["grounding_days"]) for s in proto["extra_sets"]]
    for arch, demand, seed in itertools.product(config.raw("protocol")["station_for_archetype"],
                                                proto["demand_levels"], seeds):
        yield dict(archetype=arch, demand=demand, weather="observed", envelope="conservative",
                   grounding=0, policy="P0", n=0, seed=seed)
        for (weather, envelope, grounding), policy, n in itertools.product(sets, proto["policies"], capacities):
            yield dict(archetype=arch, demand=demand, weather=weather, envelope=envelope,
                       grounding=grounding, policy=policy, n=n, seed=seed)


def execute(units, registry, cfg, code, workers=8):
    todo, done = [], []
    for u in units:
        uid = unit_id("des", u, u["seed"], cfg, code)
        side = runner.LEDGERS / f"{runner.name_of(u)}.json"
        if registry.valid(uid) and side.exists():
            done.append(json.loads(side.read_text()))
        else:
            todo.append((uid, u))
    print(f"{len(done)} units already valid, {len(todo)} to run", flush=True)
    if todo:
        with mp.get_context("spawn").Pool(workers) as pool:
            for k, (path, summary) in enumerate(pool.imap(runner.save_unit, [u for _, u in todo], chunksize=4)):
                registry.record(todo[k][0], "des", path, config_hash=cfg)
                done.append(summary)
                if (k + 1) % 500 == 0:
                    print(f"  {k + 1}/{len(todo)}", flush=True)
    return done


def main():
    cfg = config.verify_frozen()
    pilot = json.loads((ROOT / "research" / "stage_reports" / "D_pilot.json").read_text())
    level = pilot["chosen"] or sys.exit("S6: no design fits the budget")
    spec = config.raw("protocol")["des"]["ladder"][level]
    code = code_version(*CODE) + sha256_file(ROOT / "data" / "interim" / "lanes.json")[:16]
    registry = Registry()
    t = time.time()
    rows = execute(units_for(range(spec["seeds"]), spec["capacities"]), registry, cfg, code)

    # seed extension rule (protocol): p95 daily fallback trips CI half-width > 10% of the mean
    rule = config.raw("protocol")["des"]["seed_extension"]
    seeds = spec["seeds"]
    history = []
    while seeds < rule["max"]:
        frame = pd.DataFrame(rows)
        primary = frame[(frame.policy != "P0") & (frame.envelope == "conservative") & (frame.grounding == 0)]
        g = primary.groupby(["archetype", "demand", "weather", "policy", "n"])["p95_daily_fallback"]
        mean, half = g.mean(), 1.96 * g.std() / g.count() ** 0.5
        wide = ((half > rule["ci_halfwidth_over_mean"] * mean) & (mean > 0)).sum()
        history.append({"seeds": seeds, "cells_over_threshold": int(wide), "primary_cells": int(len(mean))})
        print("seed check", history[-1], flush=True)
        elapsed = time.time() - t
        if wide == 0 or elapsed * (seeds + rule["step"]) / seeds > config.raw("protocol")["des"]["budget_hours"] * 3600:
            break
        rows += execute(units_for(range(seeds, seeds + rule["step"]), spec["capacities"]), registry, cfg, code)
        seeds += rule["step"]
    else:
        frame = pd.DataFrame(rows)

    frame = pd.DataFrame(rows).drop(columns=["days"], errors="ignore").sort_values(
        ["archetype", "demand", "weather", "envelope", "grounding", "policy", "n", "seed"])
    out = ROOT / "results" / "des" / "summary"
    out.mkdir(parents=True, exist_ok=True)
    atomic_write(out / "runs.csv", frame.to_csv(index=False, float_format="%.10g", lineterminator="\n"))
    write_json(out / "design.json", {
        "level": level, "executed_capacities": spec["capacities"], "seeds": seeds, "runs": int(len(frame)),
        "wall_seconds": round(time.time() - t), "config_hash": cfg, "seed_extension_history": history,
        "demand_levels": config.raw("protocol")["des"]["demand_levels"],
        "policies": ["P0", *config.raw("protocol")["des"]["policies"]]})
    print(f"{len(frame)} runs, {seeds} seeds, {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
