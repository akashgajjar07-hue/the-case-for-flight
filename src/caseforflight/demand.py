"""Synthetic shipment ledger (class E): fixed daily quotas, seeded arrivals, keyed abort draws."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Demand:
    day: np.ndarray
    arrive: np.ndarray      # minute of day
    lane: np.ndarray
    urgent: np.ndarray
    abort_u: np.ndarray     # one uniform per shipment: identical across policies and fleets
    start: np.ndarray       # first shipment index of each day (len days + 1)

    def __len__(self) -> int:
        return len(self.arrive)


def generate(seed: int, per_day, urgent_share: float, lanes: int, days: int = 365,
             window: tuple[int, int] = (480, 1080)) -> Demand:
    """`per_day` is a constant or a sequence of daily quotas."""
    quotas = np.full(days, per_day, int) if np.isscalar(per_day) else np.asarray(per_day, int)
    day, arrive, lane, urgent, draw = [], [], [], [], []
    for d, q in enumerate(quotas):
        rng = np.random.default_rng([seed, 101, d])
        times = rng.integers(window[0], window[1], q)
        flags = np.zeros(q, bool)
        flags[: int(round(q * urgent_share))] = True
        rng.shuffle(flags)
        order = np.argsort(times, kind="stable")
        day.append(np.full(q, d))
        arrive.append(times[order])
        urgent.append(flags[order])
        lane.append(rng.integers(0, lanes, q))
        draw.append(np.random.default_rng([seed, 202, d]).random(q))
    cat = lambda x: np.concatenate(x) if x else np.array([])
    return Demand(cat(day), cat(arrive), cat(lane), cat(urgent).astype(bool), cat(draw),
                  np.concatenate(([0], np.cumsum(quotas))))
