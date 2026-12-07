"""Stage D6: 7-day pilot, hand-inspectable ledgers and a compute projection."""
import json
import resource
import time

import numpy as np

from caseforflight import config, runner
from caseforflight.checkpoint import ROOT, atomic_write, write_json
from caseforflight.resources import load_road

config.verify_frozen()
road = load_road()
arch = "dispersed_industrial"
samples, pilot = {}, []
for policy in ("P0", "P1", "P2", "P3"):
    for seed in range(3):
        unit = {"archetype": arch, "demand": 60, "weather": "observed", "envelope": "conservative",
                "grounding": 0, "policy": policy, "n": 1, "seed": seed, "days": 7}
        demand, res = runner.run_unit(unit, record_resources=True)
        pilot.append({**unit, **res.summary})
        if seed == 0:
            rng = np.random.default_rng(9)
            rows = []
            for i in sorted(rng.choice(len(demand), 20, replace=False)):
                a = int(demand.arrive[i])
                dl = a + road.urgent_deadline if demand.urgent[i] else min(a + road.standard_deadline, road.standard_cap)
                got = res.shipments["delivered"][i]
                rows.append({"id": int(i), "day": int(demand.day[i]), "arrive": a, "urgent": bool(demand.urgent[i]),
                             "lane": int(demand.lane[i]), "deadline": float(dl),
                             "mode": ["batch", "dedicated", "drone", "fallback"][res.shipments["mode"][i]] if res.shipments["mode"][i] >= 0 else "failed",
                             "delivered": None if np.isnan(got) else round(float(got), 1),
                             "reason": res.shipments["reason"][i]})
            samples[policy] = rows

# rule checks on the sampled shipments
problems = []
for policy, rows in samples.items():
    for r in rows:
        first = r["reason"].split(";")[0]
        if policy == "P0" and r["mode"] in ("drone", "fallback"):
            problems.append((policy, r["id"], "road-only policy used a drone"))
        if policy == "P3" and first.startswith("drone") and not r["urgent"]:
            problems.append((policy, r["id"], "urgent-only flew a standard parcel"))
        if first in ("batch_on_time", "courier_batch_too_slow", "cheapest_batch", "cheapest_dedicated") \
                and r["delivered"] is not None and r["delivered"] > r["deadline"] + 30 and "abort" not in r["reason"]:
            problems.append((policy, r["id"], "promised on time, delivered very late"))
        if r["delivered"] is not None and r["delivered"] < r["arrive"]:
            problems.append((policy, r["id"], "delivered before arrival"))

# timing: full simulated years at the heaviest demand
timings = []
for demand_level in (30, 60, 120):
    for policy, n in (("P0", 0), ("P2", 4)):
        unit = {"archetype": arch, "demand": demand_level, "weather": "observed", "envelope": "conservative",
                "grounding": 0, "policy": policy, "n": n, "seed": 0}
        t = time.perf_counter()
        runner.save_unit(unit)
        timings.append({"demand": demand_level, "policy": policy, "seconds": round(time.perf_counter() - t, 2)})
per_year = max(x["seconds"] for x in timings)
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9
proto = config.raw("protocol")["des"]
ladder = {}
for name, spec in proto["ladder"].items():
    per_seed = 2 * 3 * (len(proto["policies"]) * len(spec["capacities"]))   # archetypes x demand x policy x n
    main = per_seed * 2 * spec["seeds"]                                     # observed + permuted
    extra = per_seed * len(proto["extra_sets"]) * spec["seeds"]
    baseline = 2 * 3 * spec["seeds"]
    runs = main + extra + baseline
    ladder[name] = {"runs": runs, "projected_hours_on_8_workers": round(runs * per_year / 8 / 3600, 3)}
chosen = next((k for k in ("L1", "L2", "L3") if ladder[k]["projected_hours_on_8_workers"] <= proto["budget_hours"]), None)
write_json(ROOT / "research" / "stage_reports" / "D_pilot.json",
           {"pilot_runs": pilot, "samples": samples, "rule_check_problems": problems, "timings": timings,
            "peak_ram_gb": round(peak, 2), "ladder": ladder, "chosen": chosen})
lines = ["# Stage D: compute projection", "", f"Slowest simulated year: {per_year:.2f} s. Peak memory: {peak:.2f} GB.", "",
         "| Level | Runs | Projected hours (8 workers) |", "|---|---|---|"]
lines += [f"| {k} | {v['runs']} | {v['projected_hours_on_8_workers']} |" for k, v in ladder.items()]
lines += ["", f"Chosen: {chosen} (largest design within the {proto['budget_hours']} h budget).",
          f"Rule-check problems on 20 sampled shipments per policy: {len(problems)}."]
atomic_write(ROOT / "research" / "stage_reports" / "D_compute_projection.md", "\n".join(lines) + "\n")
print("\n".join(lines))
for p in ("P0", "P2", "P3"):
    print(p)
    for r in samples[p][:8]:
        print("  ", r["arrive"], "U" if r["urgent"] else "s", r["lane"], r["mode"], r["delivered"], r["deadline"], r["reason"])
