"""Month x hour-of-day stratified day-permutation control (spec v0.3 §5.5)."""
from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

CARRIED = ("state_conservative", "reasons_conservative", "state_permissive", "reasons_permissive",
           "stale")


def permute_states(states: pd.DataFrame, seed: int, station: str) -> pd.DataFrame:
    """Shuffle days independently inside each (year, month, hour) stratum."""
    out = states.sort_values(["date", "hour"]).reset_index(drop=True).copy()
    for (year, month, hour), idx in out.groupby(["year", "month", "hour"]).indices.items():
        key = [seed, zlib.crc32(station.encode()), int(year), int(month), int(hour)]
        order = np.random.default_rng(key).permutation(len(idx))
        for col in CARRIED:
            if col in out:
                values = out[col].to_numpy()[idx]
                out.loc[out.index[idx], col] = values[order]
    return out


def closure_runs(closed: np.ndarray) -> np.ndarray:
    """Lengths of consecutive closed hours in a chronological 1-D sequence."""
    padded = np.concatenate(([False], closed, [False])).astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    return edges[1::2] - edges[::2]
