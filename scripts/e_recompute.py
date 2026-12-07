"""Stage E5: independent recomputation of headline numbers from raw ledgers and grid shards.

Deliberately imports none of grid, costs, economics, verdicts, sensitivity or export:
the formulas are written again here from the specification.
"""
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
load = lambda p: json.loads((ROOT / p).read_text())
cfg = {n: yaml.safe_load((ROOT / "config" / f"{n}.yml").read_text()) for n in ("assumptions", "road", "protocol")}
A = {k: v["values"] for k, v in cfg["assumptions"]["inputs"].items()}
checks = {}


def check(name, ok_mask_or_bool, detail=""):
    ok = bool(np.all(ok_mask_or_bool))
    entry = checks.setdefault(name, {"n": 0, "failed": 0})
    entry["n"] += int(np.size(ok_mask_or_bool))
    entry["failed"] += int(np.size(ok_mask_or_bool) - np.sum(ok_mask_or_bool))
    if not ok:
        print("MISMATCH", name, detail)


# ---------- simulation: raw ledgers -> run metrics ----------
runs = pd.read_csv(ROOT / "results/des/summary/runs.csv")
names = ("{archetype}_d{demand}_{weather}_{envelope}_g{grounding}_{policy}_n{n}_s{seed}")
raw = {}
for row in runs.itertuples(index=False):
    d = row._asdict()
    z = np.load(ROOT / "results/des/ledgers" / (names.format(**d) + ".npz"))
    op = float(z["line_amount"].sum())
    arrive, urgent = z["arrive"].astype(float), z["urgent"]
    deadline = np.where(urgent, arrive + 90, np.minimum(arrive + 240, 20 * 60))
    delivered = z["delivered"].astype(float)
    on_time = ~np.isnan(delivered) & (delivered <= deadline + 1e-9)
    key = (d["archetype"], d["demand"], d["weather"], d["envelope"], d["grounding"], d["policy"], d["n"], d["seed"])
    raw[key] = (op, float(on_time[urgent].mean()), int(np.isnan(delivered).sum()),
                float(np.percentile(z["daily_fallback"], 95)))
    check("run operating cost", abs(op - d["operating_cost"]) <= 0.01, key)
    check("run urgent on-time", abs(raw[key][1] - d["on_time_urgent"]) <= 1e-6, key)
    check("run failures", raw[key][2] == d["failed_not_dispatched"], key)
    check("run p95 fallback", abs(raw[key][3] - d["p95_daily_fallback"]) <= 1e-9, key)

cells = load("results/des/summary/cells.json")["cells"]
savings = {}
for c in cells:
    key = (c["archetype"], c["demand"], c["weather"], c["envelope"], c["grounding"], c["policy"], c["n"])
    seeds = sorted(k[-1] for k in raw if k[:-1] == key)
    s = np.mean([raw[(c["archetype"], c["demand"], "observed", "conservative", 0, "P0", 0, i)][0]
                 - raw[key + (i,)][0] for i in seeds])
    savings[key] = (float(s), c["service_feasible"])
    check("cell annual saving", abs(s - c["saving_aed"]) <= 0.01, key)

# ---------- simulation verdicts ----------
design = load("results/des/summary/design.json")


def npv(capex, opex, r, years_savings):
    return -capex + sum((s - opex) / (1 + r) ** t for t, s in enumerate(years_savings, 1))


def verdict(codes):
    if all(c == "F" for c in codes):
        return "INFEASIBLE_SERVICE"
    if "I" not in codes:
        return "ROAD_WINS"
    return "CONDITIONALLY_POSITIVE" if all(c == "I" for c in codes) else "INSUFFICIENT_EVIDENCE"


for g in load("results/des/summary/verdicts.json"):
    codes = []
    for demand, ic, io, ir, it in itertools.product(design["demand_levels"], range(3), range(3), range(3), range(3)):
        feasible = []
        for policy, n in itertools.product(("P1", "P2", "P3"), design["executed_capacities"]):
            key = (g["archetype"], demand, "observed", g["envelope"], g["grounding_days"], policy, n)
            steady = (g["archetype"], demand, "observed", g["envelope"], 0, policy, n)
            if savings[key][1]:
                T = int(A["horizon"][it])
                flows = [savings[key][0]] + [savings[steady][0]] * (T - 1)
                feasible.append(npv(n * A["unit_capex"][ic] + A["hub_capex"][ic], A["fixed_opex"][io],
                                    A["discount"][ir], flows))
        codes.append("F" if not feasible else "I" if max(feasible) >= 0.005 else "N")
    check("simulated verdict", verdict(codes) == g["verdict"] and codes.count("I") == g["invest"], g["archetype"])

# ---------- analytic grid ----------
meta = load("results/grid/summary/grid_meta.json")
axes = meta["axes"]
lanes = load("data/interim/lanes.json")
exposure = load("results/exposure/summary/exposure.json")
bands = [(int(b["from"][:2]) * 60, int(b["to"][:2]) * 60, b["factor"]) for b in cfg["road"]["congestion"]["bands"]]
cong = lambda t: next((f for lo, hi, f in bands if lo <= t < hi), 1.0)
mean_cong = np.mean([cong(t) for t in range(480, 1080)])


def lane_quantities(arch, ed, rr):
    net = lanes[arch]
    minutes, km = np.array(net["minutes"]), np.array(net["km"])
    F = len(net["geodesic_km"])
    per_hour = ed / 10
    p = 1 - (1 - 1 / F) ** per_hour
    shares = []
    for j in range(F):
        total = 0.0
        for bits in range(1 << F):
            if not bits >> j & 1:
                continue
            k = bin(bits).count("1") - 1
            weight = p ** k * (1 - p) ** (F - 1 - k)
            if weight == 0:
                continue
            at, drive, stops, left = 0, 0.0, 0, [i for i in range(F) if bits >> i & 1]
            while True:
                nxt = min(left, key=lambda i: (minutes[at][i + 1], i))
                drive += minutes[at][nxt + 1]
                stops += 1
                at = nxt + 1
                left.remove(nxt)
                if nxt == j:
                    break
            late = 0
            for a in range(480, 1080):
                dep = 540 if a <= 540 else -(-a // 60) * 60
                eta = dep + max(1.0, per_hour) + drive * cong(dep) + 3 * stops
                late += (dep > 1140) or (eta - a > 90)
            total += weight * late / 600
        shares.append(total)
    shares = np.array(shares)
    ct, ck = A["c_time"][rr], A["c_km"][rr]
    c_ded = 2 * minutes[0][1:] * mean_cong / 60 * ct + 2 * km[0][1:] * ck
    tau = 2 * np.array(net["geodesic_km"]) * A["detour"][1] * 1000 / A["drone_speed"][1] / 60 + 10
    w = shares / shares.sum() if shares.sum() else np.full(F, 1 / F)
    return shares.mean(), float(w @ c_ded), float(w @ tau)


rng = np.random.default_rng(123)
memo = {}
groups = load("results/grid/summary/groups.json")
order = ["eligible_per_day", "urgent_share", "road_rate", "h", "c_d", "p_fb", "capex", "fixed_opex",
         "discount", "horizon", "n"]  # shard row order; grid_meta.json keys are sorted alphabetically
shape = tuple(len(axes[name]) for name in order)
for g in groups:
    frame = pd.read_parquet(ROOT / "results/grid/shards" / f"{g['archetype']}_{g['envelope']}_{g['grounding_days']}.parquet")
    dnpv = frame["dnpv"].to_numpy().reshape(shape)
    ok = frame["feasible"].to_numpy().reshape(shape)
    best = np.where(ok[..., 1:], dnpv[..., 1:], -np.inf).max(axis=-1)
    invest = int((best >= 0.005).sum())
    infeasible = int((~ok[..., 1:].any(axis=-1)).sum())
    codes = ["I"] * (invest > 0) + ["N"] * (best.size - invest - infeasible > 0) + ["F"] * (infeasible > 0)
    check("analytic group verdict", verdict(codes) == g["verdict"] and invest == g["invest"]
          and infeasible == g["no_feasible"], g["archetype"])
    mean = exposure["stations"][g["station"]][g["envelope"]]["mean"]
    for row in rng.integers(0, len(frame), 40):
        r = frame.iloc[int(row)]
        v = {name: axes[name][int(r[f"i_{name}"])] for name in axes}
        ed, rr = v["eligible_per_day"], int(r["i_road_rate"])
        key = (g["archetype"], ed, rr)
        if key not in memo:
            memo[key] = lane_quantities(*key)
        s, avoided, tau = memo[key]
        n, ic, T = v["n"], int(r["i_capex"]), v["horizon"]
        if n == 0:
            expected = 0.0
        else:
            gain = avoided * (1 - v["p_fb"]) - v["c_d"]
            E = ed * v["urgent_share"] * 365
            flows = []
            for days in [g["grounding_days"]] + [0] * (T - 1):
                w, h = mean[f"w_g{days}"], mean[f"h_fly_g{days}"]
                flows.append(min(E * w * s, n * h * 60 / tau) * gain)
            expected = npv(n * A["unit_capex"][ic] + A["hub_capex"][ic], v["fixed_opex"], v["discount"], flows)
        check("analytic row dNPV", abs(expected - r["dnpv"]) <= 0.01, (g["archetype"], v, expected, r["dnpv"]))

# ---------- exposure ----------
for station, block in exposure["stations"].items():
    df = pd.read_parquet(ROOT / "data/processed" / f"hourly_states_{station}.parquet")
    op = df[(df.hour >= 8) & (df.hour < 20) & df.year.isin(exposure["included_years"][station])]
    for env, v in block.items():
        check("exposure pass share", abs((op[f"state_{env}"] == "pass").mean() - v["pass_share"]) <= 1e-5, (station, env))

result = {"checks": checks, "all_match": all(c["failed"] == 0 for c in checks.values())}
(ROOT / "results/des/summary/recompute.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
raise SystemExit(0 if result["all_match"] else 1)
