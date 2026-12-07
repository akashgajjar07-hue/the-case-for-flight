"""One availability calendar (v1.1 §5.1): open = operating window AND pass AND NOT grounded."""
from __future__ import annotations

import datetime as dt

import numpy as np

OPERATING_HOURS = tuple(range(8, 20))
ARRIVAL_HOURS = tuple(range(8, 18))


def grounded_days(dates, days: int, start_month: int = 3, start_day: int = 1) -> np.ndarray:
    """Boolean per date: inside the grounding window starting 1 March of that date's year."""
    out = np.zeros(len(dates), dtype=bool)
    if days <= 0:
        return out
    for i, d in enumerate(dates):
        start = dt.date(d.year, start_month, start_day)
        out[i] = 0 <= (d - start).days < days
    return out


def open_mask(passing: np.ndarray, grounded: np.ndarray) -> np.ndarray:
    """Overlapping weather and grounding closures are one closed hour, never two."""
    return np.logical_and(passing, np.logical_not(grounded))


def open_share(open_hours: np.ndarray) -> float:
    return float(open_hours.mean()) if open_hours.size else 0.0


def demand_and_supply(open_by_day_hour: np.ndarray, first_hour: int = 8) -> tuple[float, float]:
    """From a (days x operating hours) boolean calendar return (w, H_fly).

    w: share of uniformly arriving eligible parcels (08:00-18:00) that land in an open hour.
    H_fly: open hours across the operating window.
    """
    cols = [h - first_hour for h in ARRIVAL_HOURS]
    return open_share(open_by_day_hour[:, cols]), float(open_by_day_hour.sum())
