"""Stage A sample QA (v1.1 §2.3 and A4)."""
import collections
import datetime as dt
import json

import pandas as pd

from caseforflight.checkpoint import ROOT, atomic_write, write_json
from caseforflight.weather_states import decode_frame, hourly_states, load_envelopes

WEEKS = {"sample-2024-07": dt.datetime(2024, 7, 14), "sample-2024-03": dt.datetime(2024, 3, 10)}
ENV = load_envelopes()
out, lines = [], ["# Stage A: sample data QA", "",
                  "Operating hours are 08:00-20:00 GST on the six whole GST days inside each UTC week.", ""]
for station in ("OMAA", "OMAL"):
    for label, start in WEEKS.items():
        raw = pd.read_csv(ROOT / "data" / "raw" / "metar" / f"{station}_{label}.csv")
        rows, q = decode_frame(raw)
        states = hourly_states(rows, start + dt.timedelta(days=1), start + dt.timedelta(days=7), ENV)
        op = states[(states.hour >= 8) & (states.hour < 20)]
        reps = list(rows["report"])
        temps = [r.temp_c for r in reps if r.temp_c is not None]
        winds = [r.wind_ms / 0.514444 for r in reps if r.wind_ms is not None]
        vis = [r.vis_km for r in reps if r.vis_km is not None]
        cats = collections.Counter(c for r in reps for w in r.weather for c in w.categories)
        minute = rows["time_utc"].dt.minute
        rec = {
            "station": station, "week": label, **q,
            "routine_on_hour": int((minute == 0).sum()), "off_hour_specials": int((minute != 0).sum()),
            "decode_success_pct": round(100 * (len(rows) - q["quarantined"]) / len(rows), 2),
            "duplicate_share_pct": round(100 * (q["identical_duplicates"] + q["conflicting_duplicate_rows"]) / q["raw_rows"], 2),
            "operating_hours": int(len(op)),
            "coverage_pct": round(100 * (1 - op.stale.mean()), 2),
            "stale_hour_pct": round(100 * op.stale.mean(), 2),
            "unknown_hour_pct": round(100 * (op.state_conservative == "unknown").mean(), 2),
            "gust_status": dict(collections.Counter(r.gust_status for r in reps)),
            "censored_visibility_pct": round(100 * sum(r.vis_censored for r in reps) / len(reps), 2),
            "weather_categories": dict(cats),
            "temp_c_range": [min(temps), max(temps)], "wind_kt_range": [round(min(winds)), round(max(winds))],
            "vis_km_range": [min(vis), max(vis)],
            "conservative": dict(op.state_conservative.value_counts()),
            "permissive": dict(op.state_permissive.value_counts()),
        }
        rec["conservative"] = {k: int(v) for k, v in rec["conservative"].items()}
        rec["permissive"] = {k: int(v) for k, v in rec["permissive"].items()}
        rec["checks"] = {
            "decode_ge_99": rec["decode_success_pct"] >= 99,
            "temp_plausible": -5 <= rec["temp_c_range"][0] and rec["temp_c_range"][1] <= 55,
            "wind_plausible": 0 <= rec["wind_kt_range"][0] and rec["wind_kt_range"][1] <= 60,
            "vis_plausible": 0 <= rec["vis_km_range"][0] and rec["vis_km_range"][1] <= 10,
        }
        out.append(rec)
        lines += [f"## {station} {label}", "", "```json", json.dumps(rec, indent=1), "```", ""]
        print(station, label, rec["raw_rows"], "decode", rec["decode_success_pct"], "cov", rec["coverage_pct"],
              "cons", rec["conservative"], "perm", rec["permissive"], all(rec["checks"].values()))
write_json(ROOT / "research" / "stage_reports" / "A_sample_qa.json", out)
atomic_write(ROOT / "research" / "stage_reports" / "A_sample_qa.md", "\n".join(lines))
assert all(all(r["checks"].values()) for r in out), "sample QA failed"
