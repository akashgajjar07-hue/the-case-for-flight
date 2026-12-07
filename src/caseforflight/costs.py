"""Cost lines without double counting (v1.1 §5.3)."""
from __future__ import annotations

from dataclasses import dataclass, field

TRIP_TYPES = ("batch_departure", "dedicated_trip", "fallback_trip")
OVERTIME_START = 20 * 60


def minutes_after(start: float, end: float, boundary: float = OVERTIME_START) -> float:
    return max(0.0, end - max(start, boundary))


def overtime_premium(c_time: float, vehicle_minutes_after: float, factor: float = 0.5) -> float:
    """A premium on top of the base cost, which already prices every minute at 1.0 x c_time."""
    return factor * c_time * vehicle_minutes_after / 60.0


@dataclass(frozen=True)
class Line:
    trip_id: str
    kind: str
    amount: float


@dataclass
class CostLedger:
    lines: list[Line] = field(default_factory=list)
    _based: set = field(default_factory=set)

    def trip(self, trip_id: str, kind: str, base: float, c_time: float, start: float, end: float,
             parcels: int = 0, h: float = 0.0, premium_factor: float = 0.5) -> None:
        if kind not in TRIP_TYPES:
            raise ValueError(f"unknown trip type {kind}")
        if trip_id in self._based:
            raise ValueError(f"trip {trip_id} already has a base cost line")
        self._based.add(trip_id)
        self.lines.append(Line(trip_id, kind, base))
        if kind == "batch_departure":
            self.lines.extend(Line(trip_id, "handling", h) for _ in range(parcels))
        late = minutes_after(start, end)
        if late > 0:
            self.lines.append(Line(trip_id, "overtime_premium",
                                   overtime_premium(c_time, late, premium_factor)))

    def attempt(self, attempt_id: str, c_d: float) -> None:
        self.lines.append(Line(attempt_id, "drone_attempt", c_d))

    def total(self, *kinds: str) -> float:
        return sum(x.amount for x in self.lines if not kinds or x.kind in kinds)

    def road_total(self) -> float:
        return sum(x.amount for x in self.lines if x.kind != "drone_attempt")
