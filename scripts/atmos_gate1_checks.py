"""Gate 1 for the Atmosphere redesign: check every headline the new site may show, from files in this repository.

Writes private/atmosphere/gate1/summary.json, the versioned export web/public/data/atmos/{gate1,weather_year}.json
and the public note research/atmosphere_gate1.md. Run after the two road-cost scripts.
"""
import csv
import itertools
import json

import numpy as np
import pandas as pd

from caseforflight import config, verdicts
from caseforflight.calendars import CODE, station_states
from caseforflight.checkpoint import ROOT, atomic_write, sha256_file, write_json
from caseforflight.demand import generate
from caseforflight.economics import delta_npv, investment
from caseforflight.permute import permute_states
from caseforflight.runner import LEDGERS, name_of, networks

VERSION = "gate1-2026-12-08"
a, proto = config.assumptions(), config.raw("protocol")
read = lambda rel: json.loads((ROOT / rel).read_text())
PRIVATE = ROOT / "private" / "atmosphere" / "gate1"
PUBLIC = ROOT / "web" / "public" / "data" / "atmos"
PUBLIC.mkdir(parents=True, exist_ok=True)
design = read("results/des/summary/design.json")
cells = {(c["archetype"], c["demand"], c["weather"], c["envelope"], c["grounding"], c["policy"], c["n"]): c
         for c in read("results/des/summary/cells.json")["cells"]}
des = read("results/des/summary/verdicts.json")
h_des, h_an = read("results/des/summary/hypotheses_des.json"), read("results/grid/summary/hypotheses_analytic.json")
road, prop = read("private/atmosphere/gate1/roadcost.json"), read("private/atmosphere/gate1/propagate.json")

# ---- 1. full-year weather calendar from the retained hourly records (leap years keep 366 days) ----
seed = proto["permutation_seed"]
calendar = {"hours": list(range(8, 20)), "legend": {"1": "pass", "0": "block", "u": "unknown"}, "permutation_seed": seed,
            "stations": {}}
char = {1: "1", 0: "0", -1: "u"}
for station in ("OMAA", "OMAL"):
    df = station_states(station)
    calendar["stations"][station] = {}
    for year in sorted(df.year.unique()):
        recorded = df[df.year == year]
        shuffled = permute_states(recorded, seed, station)
        entry = {}
        for envelope in ("conservative", "permissive"):
            entry[envelope] = {}
            for mode, frame in (("observed", recorded), ("permuted", shuffled)):
                grid = frame.sort_values(["date", "hour"])[f"state_{envelope}"].map(CODE).to_numpy().reshape(-1, 24)[:, 8:20]
                entry[envelope][mode] = ["".join(char[int(v)] for v in day) for day in grid]
            counts = [sorted("".join(entry[envelope][m])) for m in ("observed", "permuted")]
            assert counts[0] == counts[1], "the shuffle must keep the same hours"
            assert len(entry[envelope]["observed"]) == (366 if year % 4 == 0 else 365)
        calendar["stations"][station][str(year)] = entry
july = read("web/public/data/exposure.json")["barcode"]["OMAA"]["conservative"]["observed"]
ours = calendar["stations"]["OMAA"]["2025"]["conservative"]["observed"][181:212]
assert ["".join(char[v] for v in day) for day in july] == ours, "must agree with the existing July export"
write_json(PUBLIC / "weather_year.json", calendar, indent=None)

# ---- 2. which industrial options are ever chosen as an investment, and which lanes their drones really flew ----
chosen = {}
sets = [("conservative", 0)] + [(s["envelope"], s["grounding_days"]) for s in proto["des"]["extra_sets"]]
for env, g in sets:
    for demand, ic, io, ir, it in itertools.product(design["demand_levels"], *[range(3)] * 4):
        options = {}
        for policy, n in itertools.product(proto["des"]["policies"], design["executed_capacities"]):
            cell = cells[("dispersed_industrial", demand, "observed", env, g, policy, n)]
            steady = cells[("dispersed_industrial", demand, "observed", env, 0, policy, n)]
            T = int(a.values("horizon")[it])
            npv = delta_npv(n, investment(n, a.values("unit_capex")[ic], a.values("hub_capex")[ic]), a.values("fixed_opex")[io],
                            a.values("discount")[ir], T, [cell["saving_aed"]] + [steady["saving_aed"]] * (T - 1))
            options[(policy, n)] = (n, npv, cell["service_feasible"])
        code, n = verdicts.decide(options.values())
        if code == verdicts.INVEST:
            best = max((k for k, v in options.items() if v[0] == n and v[2]), key=lambda k: options[k][1])
            key = (demand, env, g, *best)
            chosen[key] = chosen.get(key, 0) + 1
for env, g in sets:
    group = next(x for x in des if x["archetype"] == "dispersed_industrial" and x["envelope"] == env and x["grounding_days"] == g)
    assert sum(v for k, v in chosen.items() if k[1:3] == (env, g)) == group["invest"]

net = networks()["dispersed_industrial"]
lanes = read("data/interim/lanes.json")["dispersed_industrial"]
road_km = np.array([lanes["km"][0][j + 1] for j in range(net.facilities)])
straight_km = np.array(lanes["geodesic_km"])
flown = np.zeros(net.facilities, int)
for (demand, env, g, policy, n) in chosen:
    for s in range(design["seeds"]):
        unit = dict(archetype="dispersed_industrial", demand=demand, weather="observed", envelope=env, grounding=g,
                    policy=policy, n=n, seed=s)
        mode = np.load(LEDGERS / f"{name_of(unit)}.npz")["mode"]
        lane = generate(s * 1000 + demand, demand, proto["des"]["urgent_share"], net.facilities).lane
        flown += np.bincount(lane[mode == 2], minlength=net.facilities)
span = lambda values: [round(float(values.min()), 1), round(float(np.median(values)), 1), round(float(values.max()), 1)]
lane_report = {
    "unit": "km, one way, hub to facility: min, median, max across lanes",
    "network_road_km": span(road_km), "network_straight_km": span(straight_km),
    "flown_road_km": span(road_km[flown > 0]), "flown_straight_km": span(straight_km[flown > 0]),
    "lanes_flown": int((flown > 0).sum()), "lanes_total": int(net.facilities), "successful_drone_deliveries": int(flown.sum()),
    "chosen_options": [{"demand": k[0], "envelope": k[1], "grounding": k[2], "policy": k[3], "n": k[4], "combinations": v}
                       for k, v in sorted(chosen.items())],
    "not_modelled": "aircraft range, battery endurance and payload",
    "source": "data/interim/lanes.json (from OpenStreetMap) and per-shipment run ledgers",
}

# ---- 3. one consistent sensitivity view: one input at a time around the common middle scenario ----
analytic = read("results/sensitivity/summary/analytic.json")
sensitivity_view = {arch: [{"input": r["input"], "label": r["label"],
                            "tested": [x["value"] for x in r["results"] if not (r["input"] == "eligible_per_day" and x["value"] == 0)],
                            "decisions": [x["decision"] for x in r["results"] if not (r["input"] == "eligible_per_day" and x["value"] == 0)],
                            "best_dnpv": [x["best_dnpv"] for x in r["results"] if not (r["input"] == "eligible_per_day" and x["value"] == 0)]}
                           for r in v["one_at_a_time"]["inputs"]] for arch, v in analytic.items()}

# ---- 4. fleet plausibility: industrial, urgent-only, 4 drones ----
runs = pd.read_csv(ROOT / "results" / "des" / "summary" / "runs.csv")
fleet_check = []
for demand in design["demand_levels"]:
    pick = runs[(runs.archetype == "dispersed_industrial") & (runs.demand == demand) & (runs.weather == "observed")
                & (runs.envelope == "conservative") & (runs.grounding == 0)]
    p0 = pick[pick.policy == "P0"].set_index("seed")
    p3 = pick[(pick.policy == "P3") & (pick.n == 4)].set_index("seed")
    fleet_check.append({"demand": demand,
                        "courier_trips_avoided": round(float((p0.dedicated_trips - p3.dedicated_trips - p3.fallbacks).mean())),
                        "drone_attempts": round(float(p3.attempts.mean())),
                        "road_cost_saved_aed": round(float((p0.road_cost - p3.road_cost).mean())),
                        "drone_running_cost_aed": round(float(p3.drone_cost.mean())),
                        "net_running_saving_aed": round(float((p0.operating_cost - p3.operating_cost).mean())),
                        "urgent_on_time_road": round(float(p0.on_time_urgent.mean()), 4),
                        "urgent_on_time_drone": round(float(p3.on_time_urgent.mean()), 4)})

# ---- 5. headlines ----
def group(arch, env="conservative", g=0, table=des):
    return next(x for x in table if x["archetype"] == arch and x["envelope"] == env
                and x.get("grounding_days", x.get("grounding")) == g)


alt = road["des_exact_reprice_P1_P3"]
h3, h4, h5 = h_des["H3"], h_an["H4"], h_des["H5"]
exposure = read("results/exposure/summary/exposure.json")
headlines = [
    {"id": "city_invest", "claim": "City network, cautious weather: tested combinations that favoured drones",
     "value": {"k": group("compact_urban")["invest"], "of": group("compact_urban")["combinations"]},
     "source_key": "results/des/summary/verdicts.json#/0/invest", "status": "verified",
     "note": "Unchanged when courier handover and waiting time are also charged (urgent-only and drone-first)."},
    {"id": "industrial_invest", "claim": "Industrial network, cautious weather: tested combinations that favoured drones",
     "value": {"k": group("dispersed_industrial")["invest"], "of": group("dispersed_industrial")["combinations"]},
     "source_key": "results/des/summary/verdicts.json#/3/invest", "status": "verified",
     "note": "Under the specified road-cost rule. Charging courier handover and waiting time raises it (see road_cost_rule)."},
    {"id": "h5_urgent_only_cheaper", "claim": "Cases where 'drone only for urgent parcels' had lower yearly running cost than "
     "'lowest expected cost while on time'", "value": {"k": h5["p3_cheaper_than_p2"], "of": h5["cells"],
     "other_way": h5["p2_cheaper_than_p3"]}, "source_key": "results/des/summary/hypotheses_des.json#/H5/p3_cheaper_than_p2",
     "status": "verified", "note": "Running cost = road cost plus drone attempts; excludes ownership and fixed cost. Cautious "
     "limits, recorded weather, no no-fly period. Paired 95% intervals. Unchanged under both alternative road-cost rules."},
    {"id": "h4_reversed", "claim": "Borderline calculated investments that lost their value under a 122-day no-fly stress",
     "value": {"k": h4["reversed_rows"], "of": h4["marginal_rows"], "share": h4["reversed_share"], "days": 122,
               "borderline": "positive value no greater than 15% of the purchase cost"},
     "source_key": "results/grid/summary/hypotheses_analytic.json#/H4/reversed_rows", "status": "verified",
     "note": "Calculated rows, not businesses or probabilities. About nine in ten under every road-cost rule tested."},
    {"id": "h3_fallback_peaks", "claim": "Matched cases where recorded weather gave clearly higher busy-day backup trips than "
     "shuffled weather", "value": {"higher": h3["ci_above_zero"], "lower": h3["ci_below_zero"],
     "unclear": h3["ci_includes_zero"], "of": h3["cells"]},
     "source_key": "results/des/summary/hypotheses_des.json#/H3", "status": "verified",
     "note": "Paired 95% intervals over simulation seeds. No mechanism is claimed."},
    {"id": "legacy_h3_mechanism", "claim": "Legacy explanation that the dispatcher's weather guess causes the H3 result",
     "value": None, "source_key": None, "status": "removed", "note": "Not demonstrated from the run ledgers."},
    {"id": "legacy_flip_ranking", "claim": "Legacy ranking of inputs by how often they flip the answer", "value": None,
     "source_key": None, "status": "removed", "note": "Mixed two comparison definitions and included zero demand."},
]
for station in ("OMAA", "OMAL"):
    for env in ("conservative", "permissive"):
        e = exposure["stations"][station][env]
        headlines.append({"id": f"pass_share_{station}_{env}", "claim": "Share of daytime hours passing the assumed limits",
                          "value": {"pass": e["pass_share"], "block": e["block_share"], "unknown": e["unknown_share"],
                                    "mean_closure_h": e["runs_observed"]["mean_run_h"],
                                    "mean_closure_shuffled_h": e["runs_permuted"]["mean_run_h"]},
                          "source_key": f"results/exposure/summary/exposure.json#/stations/{station}/{env}",
                          "status": "verified", "note": "Airport reports used as a stand-in for a business site."})
for h in headlines:
    h["version"] = VERSION

road_rule = {
    "baseline": "A courier trip costs driving time and distance (specification v0.3 section 5.6). Loading and stop time "
                "on scheduled vans are covered by the per-parcel handling charge (section 4.4).",
    "alternatives_extra_minutes": road["variants_extra_minutes"],
    "industrial_invest_of_243": {name: {f"{x['envelope']}_g{x['grounding']}": x["invest"] for x in groups
                                        if x["archetype"] == "dispersed_industrial"} for name, groups in alt.items()},
    "city_invest_of_243": {name: max(x["invest"] for x in groups if x["archetype"] == "compact_urban")
                           for name, groups in alt.items()},
    "group_verdicts_change": any(x["verdict"] != y["verdict"] for name in alt for x, y in zip(alt[name], alt["baseline"])),
    "h5": prop["H5"], "h4": {k: v["H4"] for k, v in prop["grid"].items()},
    "limit": "Alternative counts reprice urgent-only and drone-first exactly; the cost-aware rule would need a rerun, "
             "so alternative industrial counts could be higher.",
    "repricing_check_max_error_aed": road["check_repricing_max_abs_error"],
}
assert not road_rule["group_verdicts_change"]

summary = {"version": VERSION, "baseline_config_hash": design["config_hash"],
           "baseline_files": {p: sha256_file(ROOT / p) for p in (
               "results/des/summary/runs.csv", "results/des/summary/verdicts.json", "results/grid/summary/groups.json",
               "results/exposure/summary/exposure.json")},
           "headlines": headlines, "road_cost_rule": road_rule, "industrial_lanes": lane_report,
           "sensitivity_common_scenario": sensitivity_view, "fleet_check": fleet_check,
           "replay_matched_across_rules": True,
           "disclosures": {"weekdays_only_check": "not run", "drone_prelaunch_delay": "none in the model",
                           "regulatory_status": "Unknown", "safety": "Not assessed"}}
replay = read("web/public/data/replay.json")["policies"]
keys = lambda p: {x["id"]: (x["arrive"], x["deadline"], x["facility"], x["urgent"]) for x in replay[p]["parcels"]}
assert all(keys(p) == keys("P0") for p in replay)
write_json(PRIVATE / "summary.json", summary)
write_json(PUBLIC / "gate1.json", summary)

inv = road_rule["industrial_invest_of_243"]
NAMES = {"conservative_g0": "cautious limits", "permissive_g0": "tolerant limits", "conservative_g122": "cautious with no-fly stress"}
fmt = lambda d: ", ".join(f"{NAMES[k]} `{v}`" for k, v in d.items())
rows = "\n".join(f"| {f['demand']} | {f['courier_trips_avoided']:,} | {f['drone_attempts']:,} | {f['road_cost_saved_aed']:,} | "
                 f"{f['drone_running_cost_aed']:,} | {f['net_running_saving_aed']:,} | {f['urgent_on_time_road']:.0%} → "
                 f"{f['urgent_on_time_drone']:.0%} |" for f in fleet_check)
note = f"""# Research checks before the redesign shows numbers

Version `{VERSION}`. The original results are unchanged. Figures in code spans are written from result files by
`scripts/atmos_gate1_checks.py`.

## Road time cost

The specification prices a courier trip as driving time and distance, and prices loading and stop time for scheduled vans
through the per-parcel handling charge. The simulation follows that, so this is not treated as a coding error. It is still
a choice: courier handover and waiting time are not charged.

Tested by also charging handover, or waiting and handover:

- No simulated or calculated group verdict changed.
- City network: `{road_rule['city_invest_of_243']['lag_and_handover']}` of `243` combinations favoured drones under every rule.
- Industrial network combinations favouring drones, out of `243`:
  - specified rule: {fmt(inv['baseline'])}
  - plus handover: {fmt(inv['handover'])}
  - plus waiting and handover: {fmt(inv['lag_and_handover'])}
- The comparison of the two dispatch rules was unchanged (`{prop['H5']['20']['urgent_only_cheaper']}` of
  `{prop['H5']['20']['cases']}`).

{road_rule['limit']}

## Industrial investment cases and distance

Drones flew `{lane_report['lanes_flown']}` of `{lane_report['lanes_total']}` lanes in the favourable cases. One way, minimum to
maximum: road `{lane_report['flown_road_km'][0]}` to `{lane_report['flown_road_km'][2]}` km, straight line
`{lane_report['flown_straight_km'][0]}` to `{lane_report['flown_straight_km'][2]}` km. Aircraft range, battery endurance and
payload were not modelled.

## Falling savings at high volume (industrial, urgent-only, four drones)

| Parcels a day | Courier trips avoided | Drone attempts | Road cost saved (AED) | Drone running cost (AED) | Net (AED) | Urgent on time |
|---|---|---|---|---|---|---|
{chr(10).join('| `' + r[2:].replace(' | ', '` | `').rstrip(' |') + '` |' for r in rows.splitlines())}

At the highest volume the road-only operation can no longer keep up. Drones make far more attempts than the courier trips
they remove, so many flights rescue punctuality rather than save a paid trip. Lateness is not priced in running cost. This is a service gain, not a bug.

## Other checks

- Removed: the old flip ranking, and the old explanation of the backup-trip result.
- Replay: parcel numbers, arrival times and deadlines match across all dispatch rules.
- Weather: a full-year calendar was exported from the retained hourly records, with leap years complete and the shuffled
  view keeping exactly the same hours.
- Not run: the weekdays-only check. Regulatory status: Unknown. Safety: not assessed.
- Source tags in the dated timeline were not re-verified at the publisher in this run.
"""
atomic_write(ROOT / "research" / "atmosphere_gate1.md", note)
print(json.dumps({"lanes": lane_report, "fleet": fleet_check, "road": road_rule["industrial_invest_of_243"]}, indent=1))

# ---- the teaching example's constants, for the loading bay (arithmetic illustration, not a result) ----
import yaml  # noqa: E402

c = {k: v["value"] for k, v in yaml.safe_load((ROOT / "config" / "illustrative_constants.yml").read_text())["constants"].items()}
expected = c["attempt"] + c["fallback_prob"] * c["dedicated"]
assert round(expected, 9) == c["drone_expected"]
assert c["backup_expected"] == c["dedicated"] / c["fallback_one_in"] == expected - c["attempt"]
assert round(c["handling"] - expected, 9) == c["standard_loss"] == -c["pay_more"] and round(c["dedicated"] - expected, 9) == c["urgent_gain"]
write_json(PUBLIC / "parcel.json", {k: c[k] for k in ("handling", "dedicated", "attempt", "fallback_prob", "drone_expected",
                                                      "standard_loss", "urgent_gain", "van_parcels_atmos", "pay_more",
                                                      "fallback_one_in", "backup_expected")})

# ---- the assumed weather limits, for the Weather page (assumptions, not aircraft data) ----
env = yaml.safe_load((ROOT / "config" / "envelopes.yml").read_text())
write_json(PUBLIC / "limits.json", {k: {f: env[k][f] for f in ("wind_max_ms", "gust_max_ms", "temp_min_c", "temp_max_c", "vis_min_km")}
                                    for k in ("conservative", "permissive")})
