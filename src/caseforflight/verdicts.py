"""Mutually exclusive, exhaustive verdicts (v1.1 §5.4)."""
from __future__ import annotations

from collections.abc import Iterable

ZERO_TOLERANCE = 0.005
INVEST, NO_GAIN, NO_FEASIBLE = "INVEST", "NO_GAIN", "NO_FEASIBLE_SERVICE"
INFEASIBLE_SERVICE = "INFEASIBLE_SERVICE"
ROAD_WINS = "ROAD_WINS"
CONDITIONALLY_POSITIVE = "CONDITIONALLY_POSITIVE"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


def decide(options: Iterable[tuple[int, float, bool]], tol: float = ZERO_TOLERANCE) -> tuple[str, int]:
    """Per-combination decision from (n, dNPV, service_feasible) options. Returns (code, n)."""
    feasible = [(n, v) for n, v, ok in options if ok and n > 0]
    if not feasible:
        return NO_FEASIBLE, 0
    best = max(v for _, v in feasible)
    if best < tol:  # |dNPV| < tol is zero, and zero is "no gain"
        return NO_GAIN, 0
    return INVEST, min(n for n, v in feasible if best - v < tol)


def group_verdict(codes: Iterable[str]) -> str:
    seen = set(codes)
    if not seen:
        raise ValueError("a scenario group needs at least one combination")
    return verdict_from_counts(*(int(c in seen) for c in (INVEST, NO_GAIN, NO_FEASIBLE)))


def verdict_from_counts(invest: int, no_gain: int, no_feasible: int) -> str:
    total = invest + no_gain + no_feasible
    if total == 0:
        raise ValueError("a scenario group needs at least one combination")
    if no_feasible == total:
        return INFEASIBLE_SERVICE
    if invest == 0:
        return ROAD_WINS
    if invest == total:
        return CONDITIONALLY_POSITIVE
    return INSUFFICIENT_EVIDENCE
