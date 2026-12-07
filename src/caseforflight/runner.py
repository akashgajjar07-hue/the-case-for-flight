"""Experiment units: build inputs from frozen config, simulate, write one raw ledger per run."""
from __future__ import annotations

import io
import json
from functools import lru_cache

import numpy as np

from . import availability as av
from . import config
from .calendars import weather_calendar, year_dates
from .checkpoint import ROOT, atomic_write
from .demand import generate
from .engine import Params, ledger_digest, simulate
from .lanes import load_networks
from .resources import load_road

LEDGERS = ROOT / "results" / "des" / "ledgers"
LINE_KINDS = ("batch_departure", "dedicated_trip", "fallback_trip", "handling", "overtime_premium",
              "drone_attempt")


def base_params(**overrides) -> Params:
    a = config.assumptions()
    values = dict(c_time=a.base("c_time"), c_km=a.base("c_km"), h=a.base("h"), c_d=a.base("c_d"),
                  p_fb=a.base("p_fb"), detour=a.base("detour"), speed=a.base("drone_speed"),
                  turnaround=a.turnaround_min, lam=config.raw("policies")["lambda_late"],
                  road_kg_per_km=a.emissions["road_kg_per_km"],
                  drone_kg_per_km=a.emissions["drone_kg_per_km"])
    values.update(overrides)
    return Params(**values)


@lru_cache
def included_years() -> dict:
    data = json.loads((ROOT / "results" / "exposure" / "summary" / "exposure.json").read_text())
    return data["included_years"]


@lru_cache
def networks():
    return load_networks()


def name_of(unit: dict) -> str:
    return "{archetype}_d{demand}_{weather}_{envelope}_g{grounding}_{policy}_n{n}_s{seed}".format(**unit)


def run_unit(unit: dict, record_resources: bool = False, road_overrides: dict | None = None,
             param_overrides: dict | None = None):
    proto = config.raw("protocol")
    station = proto["station_for_archetype"][unit["archetype"]]
    years = included_years()[station]
    year = years[unit["seed"] % len(years)]
    perm = proto["permutation_seed"] + unit["seed"] if unit["weather"] == "permuted" else None
    states = weather_calendar(station, year, unit["envelope"], perm)
    grounded = av.grounded_days(year_dates(year), unit["grounding"])
    net = networks()[unit["archetype"]]
    demand = generate(unit["seed"] * 1000 + unit["demand"], unit["demand"], proto["des"]["urgent_share"],
                      net.facilities, days=unit.get("days", 365))
    days = len(demand.start) - 1
    result = simulate(net, load_road(**(road_overrides or {})), base_params(**(param_overrides or {})),
                      demand, states[:days], grounded[:days], unit["n"], unit["policy"], record_resources)
    result.summary["weather_year"] = year
    return demand, result


def save_unit(unit: dict) -> tuple[str, dict]:
    """Worker entry point: simulate and write the raw ledger atomically."""
    demand, result = run_unit(unit)
    buf = io.BytesIO()
    np.savez_compressed(
        buf,
        line_kind=np.array([LINE_KINDS.index(x.kind) for x in result.ledger.lines], np.int8),
        line_amount=np.array([x.amount for x in result.ledger.lines], np.float64),
        delivered=result.shipments["delivered"].astype(np.float64),  # full precision: recomputation tests deadlines
        mode=result.shipments["mode"],
        arrive=demand.arrive.astype(np.int16), urgent=demand.urgent,
        day=demand.day.astype(np.int16),
        daily_fallback=result.daily["fallback_trips"].astype(np.int16),
        daily_dedicated=result.daily["dedicated_trips"].astype(np.int16),
    )
    path = LEDGERS / f"{name_of(unit)}.npz"
    atomic_write(path, buf.getvalue())
    summary = {**unit, **result.summary, "digest": ledger_digest(result)}
    atomic_write(LEDGERS / f"{name_of(unit)}.json", json.dumps(summary, sort_keys=True))
    return str(path), summary
