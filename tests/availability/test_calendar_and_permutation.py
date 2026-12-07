import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from caseforflight import availability as av
from caseforflight.permute import closure_runs, permute_states


@given(st.lists(st.tuples(st.booleans(), st.booleans()), min_size=12, max_size=240))
@settings(max_examples=200, deadline=None)
def test_closed_hours_are_a_union(pairs):
    passing = np.array([p for p, _ in pairs])
    grounded = np.array([g for _, g in pairs])
    closed = ~av.open_mask(passing, grounded)
    assert closed.sum() == ((~passing) | grounded).sum()


def test_demand_and_supply_read_the_calendar_once():
    cal = np.ones((10, 12), dtype=bool)
    cal[:, 10:] = False                         # 18:00-20:00 closed: supply only
    w, h_fly = av.demand_and_supply(cal)
    assert w == 1.0 and h_fly == 100


def _synthetic():
    dates = pd.date_range("2023-01-01", "2023-03-31").date
    rows = []
    for i, d in enumerate(dates):
        for h in range(8, 20):
            s = "block" if (i // 5) % 3 == 0 else "pass"      # multi-day clusters
            rows.append({"date": d, "hour": h, "year": d.year, "month": d.month,
                         "state_conservative": s, "state_permissive": s, "stale": False,
                         "reasons_conservative": "", "reasons_permissive": ""})
    return pd.DataFrame(rows)


def test_permutation_preserves_strata_and_breaks_runs():
    base = _synthetic()
    perm = permute_states(base, 1, "OMAA")
    key = ["year", "month", "hour", "state_conservative"]
    assert base.groupby(key).size().equals(perm.groupby(key).size())
    before = closure_runs((base.state_conservative != "pass").to_numpy())
    after = closure_runs((perm.state_conservative != "pass").to_numpy())
    assert before.max() != after.max()
    assert perm.equals(permute_states(base, 1, "OMAA"))
    assert not perm.equals(permute_states(base, 2, "OMAA"))


def test_closure_runs():
    assert list(closure_runs(np.array([True, True, False, True]))) == [2, 1]
    assert list(closure_runs(np.array([False, False]))) == []
