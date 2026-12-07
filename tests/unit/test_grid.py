"""The grid path must reproduce the reference fixtures and the scalar verdict rules (Gate C)."""
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from caseforflight import grid, verdicts
from caseforflight.economics import delta_npv, grounding_shortcut
from caseforflight.lanes import Network
from caseforflight.resources import load_road

BASE = dict(s=1.0, w=0.8, h_fly=3504.0, w1=0.8, h1=3504.0, avoided=60.0, c_d=18.0, p_fb=1 / 12,
            tau=30.0, unit_capex=120_000.0, hub_capex=80_000.0, fixed_opex=60_000.0, r=0.10, years=5)


def run(**kw):
    return grid.evaluate(**{**BASE, "eligible_urgent": 3990.0, "n": 1, **kw})


def test_F7_F9_through_grid():
    out = run()
    assert float(out["attempts"]) == pytest.approx(3192)
    assert float(out["g"]) == pytest.approx(37.0)
    assert float(out["dnpv"]) == pytest.approx(20_259.87, abs=0.01)
    assert float(out["util"]) == pytest.approx(0.4555, abs=5e-5)


def test_F10_F11_F17_through_grid():
    big = run(eligible_urgent=10_000.0)
    assert (float(big["attempts"]), float(big["overflow"])) == pytest.approx((7008, 992))
    assert float(run(n=0)["dnpv"]) == 0.0 and float(run(n=0)["capacity"]) == 0.0
    assert float(run(eligible_urgent=0.0)["dnpv"]) == pytest.approx(-427_447.21, abs=0.01)


def test_break_even_gives_zero_npv_with_and_without_grounding():
    for w1, h1 in ((0.8, 3504.0), (0.53, 2300.0)):
        e = float(run(w1=w1, h1=h1)["e_star"])
        assert float(run(eligible_urgent=e, w1=w1, h1=h1)["dnpv"]) == pytest.approx(0, abs=1e-6)
    assert float(run()["e_star"]) == pytest.approx(3809.44, abs=0.01)


def test_year_one_grounding_matches_per_year_discounting():
    s = 118_104.0
    years = grounding_shortcut(s, 5, 122)
    got = run(w1=0.8 * (1 - 122 / 365), h1=3504.0 * (1 - 122 / 365))["dnpv"]
    assert float(got) == pytest.approx(delta_npv(1, 200_000, 60_000, 0.1, 5, years), abs=0.01)


def test_zero_rate_and_no_finite_break_even():
    assert float(run(r=0.0)["e_star"]) == pytest.approx(3378.38, abs=0.01)
    assert np.isnan(run(avoided=10.0)["e_star"])


opt = st.tuples(st.floats(-1e5, 1e5), st.booleans())


@given(st.lists(opt, min_size=3, max_size=3))
@settings(max_examples=300, deadline=None)
def test_vectorised_decision_equals_scalar(options):
    npv = np.array([0.0] + [v for v, _ in options])
    ok = np.array([False] + [f for _, f in options])
    code, n = grid.decide_arrays(npv, ok, [0, 1, 2, 4], axis=0)
    name, chosen = verdicts.decide(zip([1, 2, 4], npv[1:].tolist(), ok[1:].tolist()))
    assert [verdicts.INVEST, verdicts.NO_GAIN, verdicts.NO_FEASIBLE][int(code)] == name
    assert int(n) == chosen


def toy_network():
    pts = np.array([[0, 0], [4, 0], [0, 6], [8, 8]], float)
    km = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    return Network(km, km * 1.5, km[0, 1:] * 0.8, "toy")


def test_selection_share_bounds_and_monotonicity():
    net = toy_network()
    tight = grid.selection_share(net, load_road(urgent_deadline=20), 60)
    loose = grid.selection_share(net, load_road(urgent_deadline=600), 60)
    base = grid.selection_share(net, load_road(), 60)
    assert ((0 <= base) & (base <= 1)).all() and (tight >= base).all() and (base >= loose).all()
    assert loose.max() == pytest.approx(0.0, abs=0.01 + 1 / 10)


def test_tours_visit_every_requested_stop_once():
    net = toy_network()
    for mask in range(1, 8):
        order, reach, total, km = net.tours[mask]
        assert sorted(order) == [i for i in range(3) if mask >> i & 1]
        assert list(reach) == sorted(reach) and total >= reach[-1] and km > 0
