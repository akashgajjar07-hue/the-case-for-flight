"""Hourly pass / block / unknown states (spec v0.3 §4.2 steps 1-6, envelopes §4.3)."""
from __future__ import annotations

import bisect
import datetime as dt
from pathlib import Path

import pandas as pd
import yaml

from .checkpoint import ROOT
from .metar import Report, parse_report

GST = dt.timedelta(hours=4)
PASS, BLOCK, UNKNOWN = "pass", "block", "unknown"


def load_envelopes(path: Path = ROOT / "config" / "envelopes.yml") -> dict:
    return yaml.safe_load(Path(path).read_text())


def _weather_reasons(reports, env: dict, vis_min_ok: bool) -> list[str]:
    conservative_dust = env["dust"] == "any_incl_vicinity"
    reasons = set()
    for r in reports:
        for w in r.weather:
            cats = w.categories
            if "dust" in cats:
                storm = bool(set(w.phenomena) & {"DS", "SS"})
                if conservative_dust or storm or w.intensity == "+" or not vis_min_ok:
                    reasons.add("dust")
            if "haze" in cats and env["haze"] == "blocks":
                reasons.add("haze")
            if "thunder" in cats and (env["thunder"] == "ts_or_vcts" or not w.vicinity):
                reasons.add("thunder")
            if "fog_mist" in cats:
                if env["fog"] == "fg_or_br_incl_vicinity" or ("FG" in w.phenomena and not w.vicinity):
                    reasons.add("fog")
            if "precip" in cats:
                if env["precip"] == "any" or (not w.vicinity and w.intensity != "-"):
                    reasons.add("precip")
    return sorted(reasons)


def hour_state(reports: list[Report], env: dict) -> tuple[str, list[str]]:
    """State of one hour from its candidate reports."""
    if not reports:
        return UNKNOWN, ["stale"]
    wind = [r.wind_ms for r in reports if r.wind_ms is not None]
    gust = [r.gust_ms for r in reports if r.gust_status != "missing" and r.gust_ms is not None]
    temp = [r.temp_c for r in reports if r.temp_c is not None]
    vis = [r.vis_km for r in reports if r.vis_km is not None]
    missing = [name for name, vals in (("wind", wind), ("gust", gust), ("temp", temp), ("vis", vis))
               if not vals]
    if missing:
        return UNKNOWN, [f"missing_{m}" for m in missing]
    reasons = []
    if max(wind) > env["wind_max_ms"]:
        reasons.append("wind")
    if max(gust) > env["gust_max_ms"]:
        reasons.append("gust")
    if min(temp) < env["temp_min_c"]:
        reasons.append("temp_low")
    if max(temp) > env["temp_max_c"]:
        reasons.append("temp_high")
    vis_ok = min(vis) >= env["vis_min_km"]
    if not vis_ok:
        reasons.append("visibility")
    reasons += _weather_reasons(reports, env, vis_ok)
    return (BLOCK, reasons) if reasons else (PASS, [])


def decode_frame(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Deduplicate and decode raw IEM rows. Returns (rows with a Report, quality counts)."""
    rows = raw.drop_duplicates(subset=["station", "valid", "metar"]).copy()
    identical = len(raw) - len(rows)
    rows["time_utc"] = pd.to_datetime(rows["valid"], format="%Y-%m-%d %H:%M", errors="coerce")
    bad_time = int(rows["time_utc"].isna().sum())
    rows = rows[rows["time_utc"].notna()]
    rows["dup_conflict"] = rows.duplicated(subset=["station", "valid"], keep=False)
    rows["report"] = [parse_report(m, t, v, w) for m, t, v, w in
                      zip(rows["metar"], rows["tmpf"], rows["vsby"], rows["wxcodes"])]
    quarantined = rows[[not r.decoded for r in rows["report"]]]
    quality = {
        "raw_rows": int(len(raw)),
        "identical_duplicates": int(identical),
        "bad_timestamp": bad_time,
        "conflicting_duplicate_rows": int(rows["dup_conflict"].sum()),
        "quarantined": int(len(quarantined)),
        "quarantine_examples": [str(m)[:90] for m in quarantined["metar"].head(5)],
    }
    return rows.sort_values("time_utc").reset_index(drop=True), quality


def hourly_states(rows: pd.DataFrame, first_gst: dt.datetime, last_gst: dt.datetime,
                  envelopes: dict) -> pd.DataFrame:
    """One record per GST hour in [first, last) for one station, both envelopes."""
    stale = dt.timedelta(minutes=envelopes["stale_limit_min"])
    times = [t.to_pydatetime() + GST for t in rows["time_utc"]]
    reports = list(rows["report"])
    conflicts = list(rows["dup_conflict"])
    out = []
    hour = first_gst
    step = dt.timedelta(hours=1)
    while hour < last_gst:
        lo = bisect.bisect_left(times, hour)
        hi = bisect.bisect_left(times, hour + step)
        idx = list(range(lo, hi))
        if lo and hour - times[lo - 1] <= stale:
            prev = times[lo - 1]
            j = lo - 1
            while j >= 0 and times[j] == prev:   # keep conflicting duplicates together
                idx.append(j)
                j -= 1
        cands = [reports[i] for i in idx]
        rec = {"date": hour.date(), "hour": hour.hour, "year": hour.year, "month": hour.month,
               "n_reports": len(cands), "stale": not cands,
               "dup_conflict": any(conflicts[i] for i in idx)}
        for name in ("conservative", "permissive"):
            state, why = hour_state(cands, envelopes[name])
            rec[f"state_{name}"] = state
            rec[f"reasons_{name}"] = "|".join(why)
        out.append(rec)
        hour += step
    return pd.DataFrame(out)
