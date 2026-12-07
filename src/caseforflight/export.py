"""Stage F data: every number the website shows comes from the JSON written here."""
from __future__ import annotations

import csv
import itertools
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
from jsonschema import validate

from . import config, engine, runner
from .calendars import weather_calendar, year_dates
from .checkpoint import ROOT, atomic_write, sha256_file
from .economics import annual_fixed, investment

OUT = ROOT / "web" / "public" / "data"
RESULTS = ROOT / "results"
VERDICTS = ["ROAD_WINS", "INFEASIBLE_SERVICE", "INSUFFICIENT_EVIDENCE", "CONDITIONALLY_POSITIVE"]
ARCH = ("compact_urban", "dispersed_industrial")


def read(rel: str):
    return json.loads((ROOT / rel).read_text())


def write(name: str, data, required: list[str]) -> None:
    validate(data, {"type": "object", "required": required})
    atomic_write(OUT / name, json.dumps(data, separators=(",", ":"), allow_nan=False, sort_keys=True))


def cell_table():
    cells = read("results/grid/summary/cells.json")
    col = {c: i for i, c in enumerate(cells["columns"])}
    return cells, col


def flip_ranking(cells, col) -> list[dict]:
    """How often moving one input (others fixed) changes the verdict: RQ4."""
    rows = cells["rows"]
    index = {tuple(r[:7]): r[col["verdict"]] for r in rows}
    counts = {}
    outer = {"eligible_per_day": 3, "urgent_share": 4, "road_rate": 5, "fixed_opex": 6}
    for name, pos in outer.items():
        lines = {}
        for key, verdict in index.items():
            lines.setdefault(key[:pos] + key[pos + 1:], set()).add(verdict)
        counts[name] = (sum(len(v) > 1 for v in lines.values()), len(lines))
    for name in ("c_d", "p_fb", "capex", "discount", "horizon"):
        hit = sum(any(f["input"] == name for f in r[col["flips"]]) for r in rows)
        counts[name] = (hit, len(rows))
    for name, pos in (("grounding_days", 2), ("envelope", 1)):
        lines = {}
        for key, verdict in index.items():
            lines.setdefault(key[:pos] + key[pos + 1:], set()).add(verdict)
        counts[name] = (sum(len(v) > 1 for v in lines.values()), len(lines))
    return sorted(({"input": k, "changed": a, "tested": b, "share": round(a / b, 5)}
                   for k, (a, b) in counts.items()), key=lambda r: -r["share"])


def decide_data() -> dict:
    cells, col = cell_table()
    meta = read("results/grid/summary/grid_meta.json")
    a = config.assumptions()
    return {"columns": cells["columns"], "rows": cells["rows"], "axes": cells["axes"],
            "per_cell": meta["combinations_per_cell"], "per_group": meta["combinations_per_group"],
            "grid_rows": meta["rows"], "cells": meta["cells"], "capacities": [0, 1, 2, 4],
            "grounding": a.grounding["days"],
            "road_rates": [{"c_time": t, "c_km": k} for t, k in zip(a.values("c_time"), a.values("c_km"))],
            "groups": read("results/grid/summary/groups.json")}


def exposure_data() -> dict:
    src = read("results/exposure/summary/exposure.json")
    year = max(src["included_years"]["OMAA"])
    barcode = {}
    seed = config.raw("protocol")["permutation_seed"]
    for station in ("OMAA", "OMAL"):
        barcode[station] = {}
        for env in ("conservative", "permissive"):
            jul = (year_dates(year).index(year_dates(year)[0].replace(month=7, day=1)))
            take = lambda grid: grid[jul:jul + 31, 8:20].tolist()
            barcode[station][env] = {"observed": take(weather_calendar(station, year, env)),
                                     "permuted": take(weather_calendar(station, year, env, seed))}
    stations = {}
    for station, envs in src["stations"].items():
        stations[station] = {env: {k: v[k] for k in (
            "pass_share", "block_share", "unknown_share", "month_hour_pass", "month_hour_unknown",
            "block_reasons", "runs_observed", "runs_permuted", "mean", "by_year")} for env, v in envs.items()}
        for env, v in stations[station].items():
            total = v["block_share"] + v["unknown_share"] + v["pass_share"]
            assert abs(total - 1) < 1e-3
    a = config.assumptions()
    idle = [{"opex": o, "days": [{"days": d, "idle_cost": round(o * d / 365, 2)} for d in a.grounding["days"]]}
            for o in a.values("fixed_opex")]
    with open(ROOT / "research" / "regulatory_timeline.csv", newline="") as fh:
        timeline = list(csv.DictReader(fh))
    return {"stations": stations, "barcode": barcode, "barcode_year": year, "run_bins": src["run_bins"],
            "coverage": src["coverage"], "quality": src["quality"], "idle_cost": idle, "timeline": timeline,
            "years": src["years"], "reports_total": sum(q["raw_rows"] for q in src["quality"].values()),
            "min_coverage": min(r["coverage"] for r in src["coverage"])}


def des_data() -> dict:
    design = read("results/des/summary/design.json")
    cells = read("results/des/summary/cells.json")
    a = config.assumptions()
    r, years = a.base("discount"), int(a.base("horizon"))
    fixed = {}
    for n in design["executed_capacities"]:
        capex = investment(n, a.base("unit_capex"), a.base("hub_capex"))
        fixed[str(n)] = round(annual_fixed(n, capex, a.base("fixed_opex"), r, years), 2)
    for c in cells["cells"]:
        c["after_fixed_aed"] = round(c["saving_aed"] - fixed[str(c["n"])], 2)
        c["on_time_urgent_pct"] = round(c["on_time_urgent"] * 100, 3)
    hyp = read("results/des/summary/hypotheses_des.json")
    return {"design": design, "cells": cells["cells"], "baseline": cells["baseline"], "annual_fixed": fixed,
            "verdicts": read("results/des/summary/verdicts.json"),
            "hypotheses": {k: {x: y for x, y in v.items() if x != "detail"} for k, v in hyp.items()},
            "h3_cells": hyp["H3"]["detail"], "h5_cells": hyp["H5"]["detail"],
            "gap": read("results/des/summary/gap.json")}


def replay_data() -> dict:
    """One seeded day, chosen by rule: first day from 1 July with both open and closed operating hours."""
    unit = {"archetype": "dispersed_industrial", "demand": 60, "weather": "observed",
            "envelope": "conservative", "grounding": 0, "n": 2, "seed": 0}
    station = config.raw("protocol")["station_for_archetype"][unit["archetype"]]
    year = runner.included_years()[station][0]
    states = weather_calendar(station, year, "conservative")
    dates = year_dates(year)
    day = next(i for i, d in enumerate(dates) if d.month >= 7
               and 0 < (states[i, 8:20] != 1).sum() < 12)
    record: dict = {}

    class Recorder(engine.DaySim):
        def send_courier(self, i, now, kind):
            before = len(self.s.resources)
            super().send_courier(i, now, kind)
            if self.day == day and len(self.s.resources) > before:
                _, _, who, start, end, _ = self.s.resources[-1]
                record["moves"].append({"kind": "courier", "unit": who, "start": round(start + self.s.road.lag, 1),
                                        "end": round(end, 1), "stops": [int(self.s.demand.lane[i])],
                                        "fallback": kind == "fallback_trip", "parcels": [int(i)]})

        def depart(self, slot):
            before = len(self.s.resources)
            load = list(self.loads[slot])[: self.s.road.capacity]
            super().depart(slot)
            if self.day == day and len(self.s.resources) > before:
                _, _, who, start, end, _ = self.s.resources[-1]
                mask = 0
                for i in load:
                    mask |= 1 << int(self.s.demand.lane[i])
                record["moves"].append({"kind": "van", "unit": who, "start": round(start, 1), "end": round(end, 1),
                                        "stops": list(self.s.net.tours[mask][0]), "fallback": False,
                                        "parcels": [int(i) for i in load]})

        def launch(self, i, unit_, now):
            before = len(self.s.resources)
            super().launch(i, unit_, now)
            if self.day == day and len(self.s.resources) > before and self.s.resources[-1][1] == "drone":
                _, _, who, start, end, _ = self.s.resources[-1]
                aborted = "abort_" in self.s.reason[i]
                record["moves"].append({"kind": "drone", "unit": who, "start": round(start, 1), "end": round(end, 1),
                                        "stops": [int(self.s.demand.lane[i])], "fallback": False,
                                        "aborted": aborted, "parcels": [int(i)]})

    original = engine.DaySim
    policies = {}
    try:
        engine.DaySim = Recorder
        for policy in ("P0", "P1", "P2", "P3"):
            record = {"moves": []}
            demand, res = runner.run_unit({**unit, "policy": policy, "days": day + 1}, record_resources=True)
            parcels = []
            for i in range(demand.start[day], demand.start[day + 1]):
                a = int(demand.arrive[i])
                got = res.shipments["delivered"][i]
                mode = int(res.shipments["mode"][i])
                parcels.append({"id": int(i - demand.start[day] + 1), "arrive": a, "urgent": bool(demand.urgent[i]),
                                "facility": int(demand.lane[i]),
                                "deadline": int(a + 90 if demand.urgent[i] else min(a + 240, 1200)),
                                "delivered": None if np.isnan(got) else round(float(got), 1),
                                "mode": "failed" if mode < 0 else engine.MODES[mode],
                                "reason": res.shipments["reason"][i].split(";")})
            first = int(demand.start[day])
            for m in record["moves"]:
                m["parcels"] = [p - first + 1 for p in m["parcels"]]
            policies[policy] = {"parcels": parcels, "moves": sorted(record["moves"], key=lambda m: m["start"])}
    finally:
        engine.DaySim = original
    return {"archetype": unit["archetype"], "station": station, "date": dates[day].isoformat(),
            "demand": unit["demand"], "drones": unit["n"], "seed": unit["seed"],
            "states": states[day, 7:21].tolist(), "first_hour": 7, "facilities": 8, "policies": policies}


def fixtures_report(junit: str = "results/tmp/junit.xml") -> dict:
    tree = ET.parse(ROOT / junit)
    cases = []
    for case in tree.iter("testcase"):
        bad = any(child.tag in ("failure", "error") for child in case)
        skipped = any(child.tag == "skipped" for child in case)
        cases.append((case.get("classname", ""), case.get("name", ""),
                      "failed" if bad else "skipped" if skipped else "passed"))
    families, fixtures = {}, {}
    for cls, name, status in cases:
        parts = cls.split(".")
        family = parts[1] if len(parts) > 1 else parts[0]
        f = families.setdefault(family, {"passed": 0, "failed": 0, "skipped": 0})
        f[status] += 1
        if name.startswith("test_F"):
            fid = name.split("_")[1]
            if status != "passed" or fid not in fixtures:
                fixtures[fid] = status
    return {"total": len(cases), "passed": sum(c[2] == "passed" for c in cases),
            "failed": sum(c[2] == "failed" for c in cases),
            "families": [{"family": k, **v} for k, v in sorted(families.items())],
            "fixtures": [{"id": k, "status": fixtures[k]} for k in sorted(fixtures, key=lambda x: int(x[1:]))]}


def method_data() -> dict:
    with open(ROOT / "research" / "data_manifest.csv", newline="") as fh:
        manifest = [{"dataset_id": r["dataset_id"], "publisher": r["publisher"], "licence": r["licence"],
                     "rows": int(r["row_count"]) if r["row_count"] else None, "sha256": r["sha256"],
                     "url": r["exact_url"], "fetched": r["fetched_at_utc"]} for r in csv.DictReader(fh)]
    with open(ROOT / "research" / "source_register.csv", newline="") as fh:
        sources = list(csv.DictReader(fh))
    return {"hashes": read("results/audit/frozen_config_hashes.json"), "tests": fixtures_report(),
            "mutation": read("research/stage_reports/mutation.json"), "manifest": manifest, "sources": sources,
            "lanes": read("data/processed/lane_distributions.json"),
            "recompute": read("results/des/summary/recompute.json")}


def site_data(decide, exposure, des) -> dict:
    a = config.assumptions()
    cells, col = cell_table()
    typical = [r for r in cells["rows"] if r[1] == "conservative" and r[2] == 0]
    verdict_counts = {v: sum(r[col["verdict"]] == v for r in typical) for v in VERDICTS}
    return {"executed_capacities": des["design"]["executed_capacities"], "seeds": des["design"]["seeds"],
            "runs": des["design"]["runs"],
            "assumptions": {k: v.values for k, v in a.inputs.items()},
            "eligible_per_day": a.eligible_per_day["values"],
            "typical_cells": len(typical), "typical_verdicts": verdict_counts,
            "hypotheses": read("results/grid/summary/hypotheses_analytic.json"),
            "flip_ranking": flip_ranking(cells, col),
            "config_hash": config.verify_frozen()}


def build() -> None:
    config.verify_frozen()
    OUT.mkdir(parents=True, exist_ok=True)
    decide, exposure, des = decide_data(), exposure_data(), des_data()
    write("decide.json", decide, ["rows", "columns", "axes", "per_cell"])
    write("exposure.json", exposure, ["stations", "barcode", "coverage", "timeline"])
    write("des.json", des, ["design", "cells", "verdicts", "hypotheses"])
    write("sensitivity.json", read("results/sensitivity/summary/analytic.json"), list(ARCH))
    write("replay.json", replay_data(), ["policies", "states"])
    write("site.json", site_data(decide, exposure, des), ["executed_capacities", "typical_verdicts"])
    write("method.json", method_data(), ["hashes", "tests", "manifest", "sources"])
