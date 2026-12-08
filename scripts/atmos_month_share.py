"""Monthly share of operating hours within the assumed weather limits, for the Weather page row ends.

An aggregation of the frozen hourly states (no experiment is rerun). Missing reports count as not within the limits,
exactly as in the month-by-hour grid, which it is checked against.
"""
from pathlib import Path
import json

import pandas as pd

from caseforflight import availability as av
from caseforflight.checkpoint import write_json

ROOT = Path(__file__).resolve().parents[1]
summary = json.loads((ROOT / "results" / "exposure" / "summary" / "exposure.json").read_text())
out = {}
for station in ("OMAA", "OMAL"):
    df = pd.read_parquet(ROOT / "data" / "processed" / f"hourly_states_{station}.parquet")
    op = df[df.hour.isin(av.OPERATING_HOURS) & df.year.isin(summary["included_years"][station])]
    out[station] = {}
    for env in ("conservative", "permissive"):
        share = [round(float((op[op.month == m][f"state_{env}"] == "pass").mean()), 5) for m in range(1, 13)]
        grid = summary["stations"][station][env]["month_hour_pass"]
        assert all(abs(share[m] - sum(grid[m]) / len(grid[m])) < 2e-4 for m in range(12)), (station, env)
        out[station][env] = share
write_json(ROOT / "web" / "public" / "data" / "atmos" / "month_pass.json", out)
print(json.dumps(out))
