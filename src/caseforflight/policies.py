"""Spec v0.3 §9. Each policy sees only the options available at decision time."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Option:
    mode: str              # batch | dedicated | drone
    delivery: float
    feasible: bool
    cost: float = 0.0      # expected incremental cost
    p_late: float = 0.0
    slot: int = 0
    unit: int = 0
    launch: float = 0.0


def road_choice(batch: Option | None, dedicated: Option | None) -> tuple[Option | None, str]:
    """P0: batch if feasible, else dedicated, else the earliest (late) arrival."""
    if batch and batch.feasible:
        return batch, "batch_on_time"
    if dedicated and dedicated.feasible:
        return dedicated, "courier_batch_too_slow"
    late = [o for o in (batch, dedicated) if o]
    if not late:
        return None, "no_road_resource"
    return min(late, key=lambda o: o.delivery), "late_earliest_arrival"


def choose(policy: str, urgent: bool, batch: Option | None, dedicated: Option | None,
           drone: Option | None, lam: float) -> tuple[Option | None, str]:
    usable = drone is not None and drone.feasible
    if policy == "P1" and usable:
        return drone, "drone_first"
    if policy == "P3" and usable and urgent and not (batch and batch.feasible):
        return drone, "drone_urgent_batch_too_slow"
    if policy == "P2":
        feasible = [o for o in (batch, dedicated, drone) if o and o.feasible]
        if feasible:
            best = min(feasible, key=lambda o: o.cost + lam * o.p_late)   # ties keep road order
            return best, f"cheapest_{best.mode}"
    return road_choice(batch, dedicated)
