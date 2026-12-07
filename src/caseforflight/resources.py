"""Road operating rules shared by the analytic grid and the simulation."""
from __future__ import annotations

import copy
from dataclasses import dataclass

from . import config


def minutes(clock: str) -> int:
    h, m = clock.split(":")
    return int(h) * 60 + int(m)


@dataclass(frozen=True)
class Road:
    arrive_from: int
    arrive_to: int
    op_from: int
    op_to: int
    hard_stop: int
    premium_factor: float
    vans: int
    capacity: int
    interval: int
    first_dep: int
    last_dep: int
    empty_departure: str
    stop_dwell: float
    load_per_parcel: float
    couriers: int
    lag: float
    handover: float
    urgent_deadline: float
    standard_deadline: float
    standard_cap: int
    abort_recovery: float
    congestion_default: float
    congestion_bands: tuple
    congestion_scale: float = 1.0

    @property
    def slots(self) -> list[int]:
        return list(range(self.first_dep, self.last_dep + 1, self.interval))

    def congestion(self, t: float) -> float:
        factor = self.congestion_default
        for lo, hi, f in self.congestion_bands:
            if lo <= t < hi:
                factor = f
                break
        return 1.0 + (factor - 1.0) * self.congestion_scale

    def mean_arrival_congestion(self) -> float:
        span = range(self.arrive_from, self.arrive_to)
        return sum(self.congestion(t) for t in span) / len(span)


def load_road(**overrides) -> Road:
    c = copy.deepcopy(config.raw("road"))
    b, k, d = c["batch"], c["courier"], c["deadlines"]
    values = dict(
        arrive_from=minutes(c["arrival_window"][0]), arrive_to=minutes(c["arrival_window"][1]),
        op_from=minutes(c["operating_window"][0]), op_to=minutes(c["operating_window"][1]),
        hard_stop=minutes(c["hard_stop"]), premium_factor=c["overtime_premium_factor"],
        vans=b["vans"], capacity=b["capacity"], interval=b["interval_min"],
        first_dep=minutes(b["first_departure"]), last_dep=minutes(b["last_departure"]),
        empty_departure=b["empty_departure"], stop_dwell=b["stop_dwell_min"],
        load_per_parcel=b["load_min_per_parcel"], couriers=k["pool"], lag=k["dispatch_lag_min"],
        handover=k["handover_min"], urgent_deadline=d["urgent_min"],
        standard_deadline=d["standard_min"], standard_cap=minutes(d["standard_cap"]),
        abort_recovery=c["abort_recovery_min"], congestion_default=c["congestion"]["default"],
        congestion_bands=tuple((minutes(x["from"]), minutes(x["to"]), x["factor"])
                               for x in c["congestion"]["bands"]),
    )
    values.update(overrides)
    return Road(**values)
