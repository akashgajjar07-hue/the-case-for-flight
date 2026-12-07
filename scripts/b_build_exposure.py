"""Stage B2-B3: coverage classes, hourly states and the weather & grounding exposure deliverable."""
import datetime as dt

import numpy as np
import pandas as pd

from caseforflight import availability as av
from caseforflight import config
from caseforflight.calendars import operating_calendar, station_states, weather_calendar
from caseforflight.checkpoint import ROOT, write_json
from caseforflight.permute import closure_runs, permute_states
from caseforflight.weather_states import decode_frame, hourly_states, load_envelopes

cfg_hash = config.verify_frozen()
proto = config.raw("protocol")
YEARS = proto["weather_years"]
ENVS = proto["envelopes"]
ENV = load_envelopes()
GROUNDING = config.assumptions().grounding["days"]
PERM_SEEDS = [proto["permutation_seed"] + i for i in range(20)]

quality = {}
for station in ("OMAA", "OMAL"):
    raw = pd.concat([pd.read_csv(ROOT / "data" / "raw" / "metar" / f"{station}_{y}.csv", low_memory=False)
                     for y in YEARS], ignore_index=True)
    rows, q = decode_frame(raw)
    q["decode_success_pct"] = round(100 * (len(rows) - q["quarantined"]) / len(rows), 3)
    q["special_reports"] = int((rows["time_utc"].dt.minute != 0).sum())
    quality[station] = q
    states = hourly_states(rows, dt.datetime(YEARS[0], 1, 1), dt.datetime(YEARS[-1] + 1, 1, 1), ENV)
    states.to_parquet(ROOT / "data" / "processed" / f"hourly_states_{station}.parquet", index=False)
    print(station, len(rows), "reports ->", len(states), "hours", flush=True)

# B2 coverage classes (operating hours with a non-stale report)
coverage = []
for station in ("OMAA", "OMAL"):
    df = station_states(station)
    op = df[df.hour.isin(av.OPERATING_HOURS)]
    for year in YEARS:
        y = op[op.year == year]
        c = float(1 - y.stale.mean())
        cls = ("Full" if c >= proto["coverage_classes"]["full"]
               else "Partial" if c >= proto["coverage_classes"]["partial"] else "Low")
        coverage.append({"station": station, "year": year, "operating_hours": int(len(y)),
                         "coverage": round(c, 5), "class": cls,
                         "unknown_share_conservative": round(float((y.state_conservative == "unknown").mean()), 5),
                         "unknown_share_permissive": round(float((y.state_permissive == "unknown").mean()), 5)})
included = {s: [r["year"] for r in coverage if r["station"] == s and r["class"] != "Low"]
            for s in ("OMAA", "OMAL")}
assert all(included.values()), "S2: a station has no usable year"


def run_stats(grids):
    """Closure runs over the concatenated operating hours of each year."""
    runs = np.concatenate([closure_runs(~g.ravel()) for g in grids])
    days = np.concatenate([(~g).sum(axis=1) for g in grids])
    bins = [1, 2, 3, 5, 9, 13, 25, 10 ** 6]
    hist = np.histogram(runs, bins=bins)[0]
    per_year = len(grids)
    return {"runs_per_year": round(len(runs) / per_year, 2),
            "mean_run_h": round(float(runs.mean()), 3), "median_run_h": float(np.median(runs)),
            "p95_run_h": float(np.percentile(runs, 95)), "max_run_h": int(runs.max()),
            "run_histogram_per_year": [round(float(v) / per_year, 2) for v in hist],
            "days_half_closed_per_year": round(float((days >= 6).sum()) / per_year, 2),
            "days_fully_closed_per_year": round(float((days >= 12).sum()) / per_year, 2),
            "closed_hours_per_year": round(float(days.sum()) / per_year, 1)}


out = {"config_hash": cfg_hash, "years": YEARS, "included_years": included, "coverage": coverage,
       "quality": quality, "run_bins": ["1", "2", "3-4", "5-8", "9-12", "13-24", "25+"], "stations": {}}
for station in ("OMAA", "OMAL"):
    df = station_states(station)
    op = df[df.hour.isin(av.OPERATING_HOURS) & df.year.isin(included[station])]
    block = {}
    for env in ENVS:
        state = op[f"state_{env}"]
        month_hour = [[round(float((op[(op.month == m) & (op.hour == h)][f"state_{env}"] == "pass").mean()), 4)
                       for h in av.OPERATING_HOURS] for m in range(1, 13)]
        unknown_mh = [[round(float((op[(op.month == m) & (op.hour == h)][f"state_{env}"] == "unknown").mean()), 4)
                       for h in av.OPERATING_HOURS] for m in range(1, 13)]
        reasons = op[f"reasons_{env}"][state == "block"].str.split("|").explode().value_counts()
        observed = [operating_calendar(weather_calendar(station, y, env), y, 0) for y in included[station]]
        permuted = []
        for seed in PERM_SEEDS:
            permuted += [operating_calendar(weather_calendar(station, y, env, seed), y, 0)
                         for y in included[station]]
        by_year = []
        for y in included[station]:
            cal = weather_calendar(station, y, env)
            row = {"year": y}
            for g in GROUNDING:
                w, h = av.demand_and_supply(operating_calendar(cal, y, g))
                row[f"w_g{g}"], row[f"h_fly_g{g}"] = round(w, 5), h
            wu, hu = av.demand_and_supply(operating_calendar(cal, y, 0, unknown_as_pass=True))
            row["w_unknown_as_pass"], row["h_fly_unknown_as_pass"] = round(wu, 5), hu
            by_year.append(row)
        mean = {k: round(float(np.mean([r[k] for r in by_year])), 5) for k in by_year[0] if k != "year"}
        block[env] = {
            "pass_share": round(float((state == "pass").mean()), 5),
            "block_share": round(float((state == "block").mean()), 5),
            "unknown_share": round(float((state == "unknown").mean()), 5),
            "pass_share_unknown_as_pass": round(float((state != "block").mean()), 5),
            "month_hour_pass": month_hour, "month_hour_unknown": unknown_mh,
            "block_reasons": {k: int(v) for k, v in reasons.items()},
            "runs_observed": run_stats(observed), "runs_permuted": run_stats(permuted),
            "by_year": by_year, "mean": mean,
        }
    out["stations"][station] = block

# Gate B checks on the real calendar
for station in ("OMAA", "OMAL"):
    df = station_states(station)
    key = ["year", "month", "hour", "state_conservative", "state_permissive"]
    perm = permute_states(df, proto["permutation_seed"], station)
    assert df.groupby(key).size().equals(perm.groupby(key).size()), "permutation strata changed"
    for y in included[station]:
        cal = weather_calendar(station, y, "conservative")
        weather_closed = ~operating_calendar(cal, y, 0)
        both = ~operating_calendar(cal, y, 122)
        from caseforflight.calendars import year_dates
        grounded = np.repeat(av.grounded_days(year_dates(y), 122)[:, None], 12, axis=1)
        assert both.sum() == (weather_closed | grounded).sum(), "overlap counted twice"
out["gate_checks"] = {"permutation_strata_equal": True, "closed_hours_are_union": True}
write_json(ROOT / "results" / "exposure" / "summary" / "exposure.json", out)
for r in coverage:
    print(r["station"], r["year"], r["coverage"], r["class"])
for s, b in out["stations"].items():
    for env, v in b.items():
        print(s, env, "pass", v["pass_share"], "unk", v["unknown_share"], "runs obs/perm mean",
              v["runs_observed"]["mean_run_h"], v["runs_permuted"]["mean_run_h"])
