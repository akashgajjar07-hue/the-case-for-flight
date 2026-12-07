"""F18 and the accounting boundary shared by the analytic and simulated engines (spec v0.3 §5.7)."""
import numpy as np
import pytest

from caseforflight.demand import generate
from caseforflight.engine import Params, simulate
from caseforflight.grid import evaluate
from caseforflight.lanes import Network
from caseforflight.resources import load_road


def f18():
    km = np.array([[0.0, 10.0], [10.0, 0.0]])
    net = Network(km, km * 1.2, np.array([7.0]), "fixture")
    road = load_road(vans=0, couriers=200)          # dedicated-trip baseline for every shipment
    p = Params(c_time=0.0, c_km=3.0, h=2.0, c_d=18.0, p_fb=1 / 12, detour=1.4, speed=15.0,
               turnaround=10.0, deterministic_fail_every=12)
    quotas = [9] * 272 + [8] * 93
    demand = generate(5, quotas, 1.0, 1)
    states = np.ones((365, 24), np.int8)
    grounded = np.zeros(365, bool)
    base = simulate(net, road, p, demand, states, grounded, 0, "P0")
    drone = simulate(net, road, p, demand, states, grounded, 60, "P1")
    return base, drone


def test_F18_des_reproduces_analytic_exactly():
    base, drone = f18()
    s = drone.summary
    assert (s["attempts"], s["fallbacks"], s["completions"]) == (3192, 266, 2926)
    saving = base.summary["operating_cost"] - s["operating_cost"]
    assert saving == pytest.approx(118_104.00, abs=0.01)
    analytic = evaluate(eligible_urgent=3192, s=1.0, w=1.0, h_fly=4380, w1=1.0, h1=4380, avoided=60.0,
                        c_d=18.0, p_fb=1 / 12, tau=30.0, n=60, unit_capex=0, hub_capex=0, fixed_opex=0,
                        r=0.1, years=5)
    assert float(analytic["saving"]) == pytest.approx(saving, abs=0.01)
    assert base.summary["failed_not_dispatched"] == drone.summary["failed_not_dispatched"] == 0


def test_F18_cost_lines():
    base, drone = f18()
    assert base.ledger.total("dedicated_trip") == pytest.approx(3192 * 60)
    assert drone.ledger.total("fallback_trip") == pytest.approx(266 * 60)
    assert drone.ledger.total("drone_attempt") == pytest.approx(3192 * 18)
    assert drone.ledger.total("dedicated_trip") == 0
