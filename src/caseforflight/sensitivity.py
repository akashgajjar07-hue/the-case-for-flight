"""Single-point analytic evaluation and one-at-a-time / joint sweeps (spec v0.3 stage 5)."""
from __future__ import annotations

import itertools
from functools import lru_cache

import numpy as np

from . import config, grid
from .calendars import operating_calendar, weather_calendar
from .availability import demand_and_supply
from .lanes import load_networks
from .resources import load_road
from .verdicts import decide

CAPS = (1, 2, 4)


@lru_cache
def networks():
    return load_networks()


@lru_cache(maxsize=None)
def exposure_mean(station: str, years: tuple, envelope: str, days: int, unknown_as_pass=False):
    pairs = [demand_and_supply(operating_calendar(weather_calendar(station, y, envelope), y, days,
                                                  unknown_as_pass)) for y in years]
    return tuple(float(np.mean(x)) for x in zip(*pairs))


@lru_cache(maxsize=None)
def share_for(arch: str, ed: float, deadline: float, interval: int, congestion: float):
    road = load_road(urgent_deadline=deadline, interval=interval, congestion_scale=congestion)
    return grid.selection_share(networks()[arch], road, ed)


def base_params() -> dict:
    a = config.assumptions()
    base = config.raw("protocol")["sensitivity"]["base"]
    road = load_road()
    p = {name: a.base(name) for name in ("urgent_share", "c_d", "p_fb", "unit_capex", "hub_capex",
                                          "fixed_opex", "discount", "detour", "drone_speed",
                                          "c_time", "c_km", "h")}
    p.update(eligible_per_day=base["eligible_per_day"], horizon=int(a.base("horizon")),
             salvage_share=a.salvage_share["base"], envelope=base["envelope"],
             grounding_days=base["grounding_days"], urgent_deadline=road.urgent_deadline,
             batch_interval=road.interval, congestion_scale=1.0, unknown_as_pass=False)
    return p


def sweeps() -> dict:
    """name -> (label, list of (display value, parameter overrides))."""
    a = config.assumptions()
    r = config.raw("road")["sensitivity"]

    def level(name, label):
        return label, [(v, {name: v}) for v in a.values(name)]

    return {
        "eligible_per_day": ("Eligible parcels per day",
                             [(v, {"eligible_per_day": v}) for v in a.eligible_per_day["values"]]),
        "urgent_share": level("urgent_share", "Urgent share"),
        "road_rate": ("Road cost level (driver time and km)",
                      [(lv, {"c_time": t, "c_km": k}) for lv, t, k in
                       zip(config.LEVELS, a.values("c_time"), a.values("c_km"))]),
        "fixed_opex": level("fixed_opex", "Drone fixed cost per year"),
        "capex": ("Drone and hub capital",
                  [(lv, {"unit_capex": u, "hub_capex": h}) for lv, u, h in
                   zip(config.LEVELS, a.values("unit_capex"), a.values("hub_capex"))]),
        "c_d": level("c_d", "Cost per drone attempt"),
        "p_fb": level("p_fb", "Fallback probability"),
        "discount": level("discount", "Discount rate"),
        "horizon": ("Horizon (years)", [(int(v), {"horizon": int(v)}) for v in a.values("horizon")]),
        "salvage_share": ("Salvage share", [(v, {"salvage_share": v}) for v in a.salvage_share["sensitivity"]]),
        "envelope": ("Weather envelope", [(v, {"envelope": v}) for v in ("conservative", "permissive")]),
        "grounding_days": ("Grounding days in year 1",
                           [(v, {"grounding_days": v}) for v in a.grounding["days"]]),
        "unknown_as_pass": ("Unknown weather hours counted as", [("closed", {"unknown_as_pass": False}),
                                                                ("open", {"unknown_as_pass": True})]),
        "detour": level("detour", "Flight detour factor"),
        "drone_speed": level("drone_speed", "Drone speed (m/s)"),
        "urgent_deadline": ("Urgent deadline (minutes)",
                            [(v, {"urgent_deadline": v}) for v in r["urgent_deadline_min"]]),
        "batch_interval": ("Minutes between van runs",
                           [(v, {"batch_interval": v}) for v in r["interval_min"]]),
        "congestion": ("Road congestion", [(k, {"congestion_scale": v})
                                           for k, v in r["congestion_scale"].items()]),
    }


def point(arch: str, p: dict, station: str, years: tuple) -> dict:
    a = config.assumptions()
    net = networks()[arch]
    road = load_road(urgent_deadline=p["urgent_deadline"], interval=p["batch_interval"],
                     congestion_scale=p["congestion_scale"])
    share = share_for(arch, p["eligible_per_day"], p["urgent_deadline"], p["batch_interval"],
                      p["congestion_scale"])
    s, avoided, tau = grid.lane_quantities(net, road, p["c_time"], p["c_km"], share, p["detour"],
                                           p["drone_speed"], a.turnaround_min)
    w, h = exposure_mean(station, years, p["envelope"], 0, p["unknown_as_pass"])
    w1, h1 = exposure_mean(station, years, p["envelope"], p["grounding_days"], p["unknown_as_pass"])
    out = grid.evaluate(
        eligible_urgent=p["eligible_per_day"] * p["urgent_share"] * grid.DAYS, s=s, w=w, h_fly=h,
        w1=w1, h1=h1, avoided=avoided, c_d=p["c_d"], p_fb=p["p_fb"], tau=tau, n=np.array(CAPS),
        unit_capex=p["unit_capex"], hub_capex=p["hub_capex"], fixed_opex=p["fixed_opex"],
        r=p["discount"], years=p["horizon"], salvage_share=p["salvage_share"])
    ok = grid.feasible(out)
    code, n = decide(zip(CAPS, out["dnpv"].tolist(), ok.tolist()))
    finite = out["e_star"][np.isfinite(out["e_star"])]
    return {"decision": code, "n": n, "best_dnpv": float(out["dnpv"].max()),
            "dnpv": dict(zip(map(str, CAPS), out["dnpv"].round(2).tolist())),
            "e_star": float(finite.min()) if finite.size else None, "g": float(out["g"]),
            "s": s, "avoided": avoided, "tau": tau, "w": w, "h_fly": h,
            "attempts_n1": float(out["attempts"][0])}


def one_at_a_time(arch: str, station: str, years: tuple) -> dict:
    base = base_params()
    ref = point(arch, base, station, years)
    rows = []
    for name, (label, values) in sweeps().items():
        results = []
        for shown, over in values:
            res = point(arch, {**base, **over}, station, years)
            results.append({"value": shown, "decision": res["decision"], "n": res["n"],
                            "best_dnpv": round(res["best_dnpv"], 2),
                            "e_star": None if res["e_star"] is None else round(res["e_star"], 1)})
        npvs = [r["best_dnpv"] for r in results]
        rows.append({"input": name, "label": label, "results": results,
                     "swing": round(max(npvs) - min(npvs), 2),
                     "flips": len({r["decision"] for r in results}) > 1})
    rows.sort(key=lambda r: -r["swing"])
    return {"base": {k: ref[k] for k in ("decision", "n", "dnpv", "e_star", "g", "s", "avoided",
                                         "tau", "w", "h_fly")}, "inputs": rows}


def joint(arch: str, station: str, years: tuple, top: list[str]) -> dict:
    base, table = base_params(), sweeps()
    cells = []
    for combo in itertools.product(*(table[name][1] for name in top)):
        over = {}
        for _, o in combo:
            over.update(o)
        res = point(arch, {**base, **over}, station, years)
        cells.append({"values": [v for v, _ in combo], "decision": res["decision"], "n": res["n"],
                      "best_dnpv": round(res["best_dnpv"], 2)})
    counts = {c: sum(x["decision"] == c for x in cells) for c in {x["decision"] for x in cells}}
    return {"inputs": top, "combinations": len(cells), "counts": counts, "cells": cells}
