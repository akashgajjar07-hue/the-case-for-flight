"""Hub-and-facility lanes per archetype, tours and per-lane derived quantities."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from .checkpoint import ROOT

LANES = ROOT / "data" / "interim" / "lanes.json"     # internal: never published


@dataclass(frozen=True)
class Network:
    """Node 0 is the hub; 1..F are anonymised facilities."""

    km: np.ndarray            # road km between nodes
    minutes: np.ndarray       # free-flow minutes between nodes
    geodesic_km: np.ndarray   # hub -> facility straight line (length F)
    source: str = "osm"

    @property
    def facilities(self) -> int:
        return len(self.geodesic_km)

    @property
    def lane_km(self) -> np.ndarray:
        return self.km[0, 1:]

    @property
    def lane_minutes(self) -> np.ndarray:
        return self.minutes[0, 1:]

    def drone_km(self, detour: float) -> np.ndarray:
        return self.geodesic_km * detour

    def drone_minutes(self, detour: float, speed_ms: float) -> np.ndarray:
        """One-way flight minutes."""
        return self.drone_km(detour) * 1000.0 / speed_ms / 60.0

    def tau(self, detour: float, speed_ms: float, turnaround: float) -> np.ndarray:
        return 2 * self.drone_minutes(detour, speed_ms) + turnaround

    @cached_property
    def tours(self) -> list[tuple]:
        """For every subset of facilities (bitmask): (order, cumulative drive min, total min, total km)."""
        out = [((), (), 0.0, 0.0)]
        for mask in range(1, 1 << self.facilities):
            left = [i + 1 for i in range(self.facilities) if mask >> i & 1]
            at, clock, dist = 0, 0.0, 0.0
            order, reach = [], []
            while left:
                nxt = min(left, key=lambda j: (self.minutes[at, j], j))
                clock += self.minutes[at, nxt]
                dist += self.km[at, nxt]
                order.append(nxt - 1)
                reach.append(clock)
                left.remove(nxt)
                at = nxt
            out.append((tuple(order), tuple(reach), clock + self.minutes[at, 0], dist + self.km[at, 0]))
        return out


def load_networks(path=LANES) -> dict[str, Network]:
    data = json.loads(path.read_text())
    return {name: Network(np.array(v["km"]), np.array(v["minutes"]), np.array(v["geodesic_km"]),
                          v["source"]) for name, v in data.items()}
