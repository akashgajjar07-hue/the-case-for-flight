"""Stage C: full Cartesian analytic grid, verdicts, sensitivity and analytic hypotheses."""
import json

import numpy as np
import pandas as pd

from caseforflight import config, grid, sensitivity, verdicts
from caseforflight.checkpoint import Registry, ROOT, atomic_write, code_version, sha256_file, unit_id, write_json
from caseforflight.resources import load_road

cfg = config.verify_frozen()
a, proto = config.assumptions(), config.raw("protocol")
exposure = json.loads((ROOT / "results" / "exposure" / "summary" / "exposure.json").read_text())
nets = sensitivity.networks()
road = load_road()
SHARDS = ROOT / "results" / "grid" / "shards"
SUMMARY = ROOT / "results" / "grid" / "summary"
SHARDS.mkdir(parents=True, exist_ok=True)
registry = Registry()
code = code_version("grid", "economics", "availability", "calendars", "resources", "lanes", "verdicts")
inputs_hash = sha256_file(ROOT / "data" / "interim" / "lanes.json") + sha256_file(
    ROOT / "results" / "exposure" / "summary" / "exposure.json")

AXES = {
    "eligible_per_day": a.eligible_per_day["values"], "urgent_share": a.values("urgent_share"),
    "road_rate": list(config.LEVELS), "h": a.values("h"), "c_d": a.values("c_d"), "p_fb": a.values("p_fb"),
    "capex": list(config.LEVELS), "fixed_opex": a.values("fixed_opex"), "discount": a.values("discount"),
    "horizon": [int(v) for v in a.values("horizon")], "n": proto["analytic"]["capacities"],
}
SHAPE = tuple(len(v) for v in AXES.values())
NAMES = list(AXES)


def axis(name, values):
    shape = [1] * len(NAMES)
    shape[NAMES.index(name)] = len(values)
    return np.asarray(values, float).reshape(shape)


def two_axis(first, second, table):
    shape = [1] * len(NAMES)
    shape[NAMES.index(first)], shape[NAMES.index(second)] = table.shape
    return table.reshape(shape)


groups, cells, h4 = [], [], {"marginal": 0, "reversed": 0, "by_group": []}
marginal_cache = {}
CELL_AXES = ["eligible_per_day", "urgent_share", "road_rate", "fixed_opex"]
INNER = tuple(i for i, n in enumerate(NAMES[:-1]) if n not in CELL_AXES)

for arch, station in proto["station_for_archetype"].items():
    net = nets[arch]
    shares = [sensitivity.share_for(arch, ed, road.urgent_deadline, road.interval, 1.0)
              for ed in AXES["eligible_per_day"]]
    s = np.array([x.mean() for x in shares])
    A = np.zeros((len(shares), 3))
    tau = np.zeros(len(shares))
    for i, share in enumerate(shares):
        for j, (ct, ck) in enumerate(zip(a.values("c_time"), a.values("c_km"))):
            _, A[i, j], tau[i] = grid.lane_quantities(net, road, ct, ck, share, a.base("detour"),
                                                      a.base("drone_speed"), a.turnaround_min)
    for env in proto["envelopes"]:
        mean = exposure["stations"][station][env]["mean"]
        for gd in a.grounding["days"]:
            key = f"{arch}|{env}|{gd}"
            e = axis("eligible_per_day", AXES["eligible_per_day"]) * axis("urgent_share", AXES["urgent_share"]) * grid.DAYS
            out = grid.evaluate(
                eligible_urgent=e, s=axis("eligible_per_day", s), w=mean["w_g0"], h_fly=mean["h_fly_g0"],
                w1=mean[f"w_g{gd}"], h1=mean[f"h_fly_g{gd}"], avoided=two_axis("eligible_per_day", "road_rate", A),
                c_d=axis("c_d", AXES["c_d"]), p_fb=axis("p_fb", AXES["p_fb"]),
                tau=axis("eligible_per_day", tau), n=axis("n", AXES["n"]).astype(int),
                unit_capex=axis("capex", a.values("unit_capex")), hub_capex=axis("capex", a.values("hub_capex")),
                fixed_opex=axis("fixed_opex", AXES["fixed_opex"]), r=axis("discount", AXES["discount"]),
                years=axis("horizon", AXES["horizon"]), salvage_share=a.salvage_share["base"])
            full = {k: np.broadcast_to(out[k], SHAPE) for k in
                    ("dnpv", "util", "overflow", "e_star", "attempts")}
            ok = grid.feasible(full)
            uid = unit_id("grid", key, None, cfg, code + inputs_hash)
            path = SHARDS / (key.replace("|", "_") + ".parquet")
            if not registry.valid(uid):
                idx = np.indices(SHAPE, dtype=np.int8).reshape(len(SHAPE), -1)
                frame = pd.DataFrame({f"i_{n}": idx[i] for i, n in enumerate(NAMES)})
                for col in ("dnpv", "util", "overflow", "e_star"):
                    frame[col] = full[col].ravel().astype("float64" if col == "dnpv" else "float32")
                frame["feasible"] = ok.ravel()
                tmp = path.with_suffix(".tmp")
                frame.to_parquet(tmp, index=False, compression="zstd")
                tmp.replace(path)
                registry.record(uid, "grid", path, inputs_hash=inputs_hash[:16], config_hash=cfg)

            dec, chosen = grid.decide_arrays(full["dnpv"], ok, AXES["n"], axis=-1)
            counts = [int((dec == c).sum()) for c in range(3)]
            groups.append({"archetype": arch, "station": station, "envelope": env, "grounding_days": gd,
                           "verdict": verdicts.verdict_from_counts(*counts), "combinations": int(dec.size),
                           "invest": counts[0], "no_gain": counts[1], "no_feasible": counts[2],
                           "invest_share": round(counts[0] / dec.size, 5),
                           "invest_n": {str(n): int((chosen == n).sum()) for n in (1, 2, 4)}})

            c_invest, c_gain, c_infeasible = [(dec == c).sum(axis=INNER) for c in range(3)]
            base_idx = lambda arr: arr[:, :, :, 1, 1, 1, 1, :, 1, 1]      # inner inputs at base
            b_npv, b_util, b_dec, b_n, b_e = (base_idx(full["dnpv"]), base_idx(full["util"]),
                                              base_idx(dec), base_idx(chosen), base_idx(full["e_star"]))
            # one inner input moved at a time from base: which of them changes the decision?
            inner_pos = {"c_d": 4, "p_fb": 5, "capex": 6, "discount": 8, "horizon": 9}
            for ic in np.ndindex(c_invest.shape):
                ed, u, rr, op = ic
                flips = []
                for name, pos in inner_pos.items():
                    index = [ed, u, rr, 1, 1, 1, 1, op, 1, 1]
                    index[pos] = slice(None)
                    line = dec[tuple(index)]
                    if len(set(line.tolist())) > 1:
                        flips.append({"input": name, "decisions": line.tolist()})
                finite = b_e[ic][np.isfinite(b_e[ic])]
                cells.append([
                    arch, env, gd, ed, u, rr, op,
                    verdicts.verdict_from_counts(int(c_invest[ic]), int(c_gain[ic]), int(c_infeasible[ic])),
                    int(c_invest[ic]), int(c_gain[ic]), int(c_infeasible[ic]),
                    int(b_dec[ic]), int(b_n[ic]), [round(float(v)) for v in b_npv[ic]],
                    [round(float(v), 3) for v in b_util[ic]],
                    None if not finite.size else round(float(finite.min())), flips])

            if gd == 0:
                n_arr = np.broadcast_to(axis("n", AXES["n"]), SHAPE)
                capex = n_arr * np.broadcast_to(axis("capex", a.values("unit_capex")), SHAPE) \
                    + np.broadcast_to(axis("capex", a.values("hub_capex")), SHAPE)
                marginal_cache[(arch, env)] = (n_arr > 0) & (full["dnpv"] > 0) & (full["dnpv"] <= 0.15 * capex)
            if gd == 122:
                m = marginal_cache[(arch, env)]
                rev = int((full["dnpv"][m] < verdicts.ZERO_TOLERANCE).sum())
                h4["marginal"] += int(m.sum())
                h4["reversed"] += rev
                h4["by_group"].append({"archetype": arch, "envelope": env, "marginal": int(m.sum()), "reversed": rev})
            print(key, groups[-1]["verdict"], counts, flush=True)

rows_total = int(np.prod(SHAPE)) * len(groups)
write_json(SUMMARY / "groups.json", groups)
write_json(SUMMARY / "cells.json", {
    "columns": ["archetype", "envelope", "grounding_days", "i_ed", "i_urgent", "i_road", "i_opex", "verdict",
                "invest", "no_gain", "no_feasible", "base_decision", "base_n", "base_dnpv_n0124",
                "base_util_n0124", "base_e_star", "flips"],
    "axes": {k: AXES[k] for k in AXES}, "rows": cells}, indent=None)
write_json(SUMMARY / "grid_meta.json", {
    "config_hash": cfg, "rows": rows_total, "expected_rows": int(np.prod(SHAPE)) * 2 * 2 * 4,
    "shards": len(groups), "axes": AXES, "combinations_per_group": int(np.prod(SHAPE[:-1])),
    "combinations_per_cell": int(np.prod([SHAPE[i] for i in INNER])),
    "cells": len(cells)})

# Sensitivity (C3)
years = {s: tuple(v) for s, v in exposure["included_years"].items()}
sens = {}
for arch, station in proto["station_for_archetype"].items():
    oat = sensitivity.one_at_a_time(arch, station, years[station])
    top = [r["input"] for r in oat["inputs"][:proto["sensitivity"]["joint_top_k"]]]
    sens[arch] = {"one_at_a_time": oat, "joint": sensitivity.joint(arch, station, years[station], top)}
write_json(ROOT / "results" / "sensitivity" / "summary" / "analytic.json", sens)

# Hypotheses H1, H2, H4 (rules pre-registered in config/protocol.yml)
margins = []
for arch in proto["station_for_archetype"]:
    net = nets[arch]
    for ct, ck in zip(a.values("c_time"), a.values("c_km")):
        c_ded = 2 * net.lane_minutes * road.mean_arrival_congestion() / 60 * ct + 2 * net.lane_km * ck
        for h in a.values("h"):
            for cd in a.values("c_d"):
                for p in a.values("p_fb"):
                    margins.extend((h - (cd + p * c_ded)).tolist())
H1 = {"status": "supported" if max(margins) < 0 else "not supported", "combinations": len(margins),
      "best_case_saving_aed": round(max(margins), 2), "worst_case_saving_aed": round(min(margins), 2),
      "note": "True by construction of the tested ranges: the largest handling saving is below the cheapest drone attempt."}

h2_rows = []
for arch, block in sens.items():
    base_e = block["one_at_a_time"]["base"]["e_star"]
    spread = {}
    for r in block["one_at_a_time"]["inputs"]:
        if r["input"] in ("fixed_opex", "road_rate", "envelope"):
            values = [x["e_star"] for x in r["results"]]
            spread[r["input"]] = None if any(v is None for v in values) else round(max(values) / min(values), 4)
    inf = lambda v: float("inf") if v is None else v
    holds = None if base_e is None else bool(inf(spread["fixed_opex"]) > inf(spread["envelope"])
                                             and inf(spread["road_rate"]) > inf(spread["envelope"]))
    h2_rows.append({"archetype": arch, "base_e_star": None if base_e is None else round(base_e),
                    "max_over_min": spread, "holds": holds})
tested = [r["holds"] for r in h2_rows if r["holds"] is not None]
H2 = {"status": "inconclusive" if not tested else "supported" if all(tested) else "not supported",
      "archetypes": h2_rows, "note": "A null ratio means at least one tested value has no finite break-even volume."}
H4 = {"status": ("inconclusive" if not h4["marginal"] else
                 "supported" if h4["reversed"] == h4["marginal"] else "not supported"),
      "marginal_rows": h4["marginal"], "reversed_rows": h4["reversed"],
      "reversed_share": round(h4["reversed"] / h4["marginal"], 5) if h4["marginal"] else None,
      "by_group": h4["by_group"]}
write_json(SUMMARY / "hypotheses_analytic.json", {"H1": H1, "H2": H2, "H4": H4})
print("rows", rows_total, "H1", H1["status"], "H2", H2["status"], "H4", H4["status"], H4["reversed_share"])
