"""Hourly weather calendars (365 days x 24 GST hours) and the combined availability calendar."""
from __future__ import annotations

import datetime as dt
from functools import lru_cache

import numpy as np
import pandas as pd

from . import availability as av
from .checkpoint import ROOT
from .permute import permute_states

CODE = {"pass": 1, "block": 0, "unknown": -1}
STATES = ROOT / "data" / "processed"


@lru_cache
def station_states(station: str) -> pd.DataFrame:
    df = pd.read_parquet(STATES / f"hourly_states_{station}.parquet")
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


@lru_cache(maxsize=512)
def weather_calendar(station: str, year: int, envelope: str, permute_seed: int | None = None) -> np.ndarray:
    """First 365 days of `year`: 1 pass, 0 block, -1 unknown."""
    df = station_states(station)
    df = df[df.year == year]
    if permute_seed is not None:
        df = permute_states(df, permute_seed, station)
    df = df.sort_values(["date", "hour"])
    grid = df[f"state_{envelope}"].map(CODE).to_numpy(np.int8).reshape(-1, 24)[:365]
    grid.setflags(write=False)
    return grid


def year_dates(year: int) -> list[dt.date]:
    return [dt.date(year, 1, 1) + dt.timedelta(d) for d in range(365)]


def operating_calendar(states: np.ndarray, year: int, grounding_days: int,
                       unknown_as_pass: bool = False) -> np.ndarray:
    """(365 x 12) open flags for 08:00-20:00: pass AND NOT grounded. Unknown is closed."""
    window = states[:, list(av.OPERATING_HOURS)]
    passing = window != 0 if unknown_as_pass else window == 1
    grounded = av.grounded_days(year_dates(year), grounding_days)
    return av.open_mask(passing, np.repeat(grounded[:, None], window.shape[1], axis=1))
