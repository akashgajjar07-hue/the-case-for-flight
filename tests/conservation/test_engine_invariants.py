"""Conservation, resources, grounding, no free drain, leakage, fairness, n = 0 and reproducibility."""
import collections

import numpy as np
import pytest

from caseforflight.demand import generate
from caseforflight.engine import Params, ledger_digest, simulate
from caseforflight.lanes import Network
from caseforflight.resources import load_road

DAYS = 40


def network():
    rng = np.random.default_rng(3)
    pts = np.vstack([[0, 0], rng.uniform(-14, 14, (8, 2))])
    km = np.linalg.norm(pts[:, None] - pts[None], axis=2) * 1.3
    return Network(km, km * 1.4, np.linalg.norm(pts[1:], axis=1), "toy")


NET = network()
ROAD = load_road()
PARAMS = Params(c_time=50, c_km=1, h=2, c_d=18, p_fb=1 / 12, detour=1.4, speed=15, turnaround=10)


def weather(seed=1):
    rng = np.random.default_rng(seed)
    states = np.ones((DAYS, 24), np.int8)
    states[rng.random((DAYS, 24)) < 0.25] = 0
    states[rng.random((DAYS, 24)) < 0.03] = -1
    return states


def run(policy="P1", n=2, per_day=90, grounded=None, states=None, road=ROAD, seed=4, record=True):
    demand = generate(seed, per_day, 0.2, 8, days=DAYS)
    grounded = np.zeros(DAYS, bool) if grounded is None else grounded
    states = weather() if states is None else states
    return demand, simulate(NET, road, PARAMS, demand, states, grounded, n, policy, record)


@pytest.mark.parametrize("policy", ["P0", "P1", "P2", "P3"])
@pytest.mark.parametrize("per_day", [30, 240])
def test_conservation_and_resources(policy, per_day):
    demand, res = run(policy, per_day=per_day)
    s = res.summary
    assert s["delivered"] + s["failed_not_dispatched"] == len(demand)
    done = ~np.isnan(res.shipments["delivered"])
    assert (res.shipments["mode"][done] >= 0).all() and (res.shipments["mode"][~done] == -1).all()
    assert (res.shipments["delivered"][done] >= demand.arrive[done]).all()
    by_unit = collections.defaultdict(list)
    for day, kind, unit, start, end, _ in res.resources:
        by_unit[(day, kind, unit)].append((start, end))
        if kind != "drone":
            assert end <= ROAD.hard_stop + 1e-9                 # nothing moves after 21:00
        else:
            assert end - start >= PARAMS.turnaround             # busy until return and turnaround
    for spans in by_unit.values():
        spans.sort()
        assert all(b[0] >= a[1] - 1e-9 for a, b in zip(spans, spans[1:]))
    fleet = ROAD.vans + ROAD.couriers
    assert (res.daily["overtime_vehicle_min"] <= fleet * 60 + 1e-9).all()


def test_each_trip_has_exactly_one_base_line_and_attempts_are_charged():
    _, res = run("P1", per_day=120)
    bases = collections.Counter(x.trip_id for x in res.ledger.lines
                                if x.kind in ("batch_departure", "dedicated_trip", "fallback_trip"))
    assert max(bases.values()) == 1
    s = res.summary
    assert res.ledger.total("drone_attempt") == pytest.approx(s["attempts"] * PARAMS.c_d)
    assert sum(x.kind == "fallback_trip" for x in res.ledger.lines) == s["fallbacks"]
    # every attempt completes or aborts; an abort gets a courier or ends as a failed parcel
    assert s["attempts"] == s["completions"] + s["aborts"] > 0
    assert s["aborts"] == s["fallbacks"] + s["aborts_unserved"] and s["aborts_unserved"] >= 0
    assert s["aborts_unserved"] <= s["failed_not_dispatched"]
    assert sum(x.kind == "handling" for x in res.ledger.lines) == int((res.shipments["mode"] == 0).sum())
    assert res.ledger.total() == pytest.approx(s["operating_cost"])


def test_batch_departures_are_never_empty_or_overfull():
    _, res = run("P0", per_day=240)
    handled = collections.Counter(x.trip_id for x in res.ledger.lines if x.kind == "handling")
    departures = [x.trip_id for x in res.ledger.lines if x.kind == "batch_departure"]
    assert departures and all(1 <= handled[t] <= ROAD.capacity for t in departures)


def test_zero_drones_is_the_road_baseline():
    _, p0 = run("P0", 0)
    for policy in ("P1", "P2", "P3"):
        _, res = run(policy, 0)
        assert ledger_digest(res) == ledger_digest(p0)


def test_no_dispatch_while_grounded():
    grounded = np.zeros(DAYS, bool)
    grounded[10:25] = True
    _, res = run("P1", per_day=120, grounded=grounded)
    assert res.daily["attempts"][10:25].sum() == 0 and res.daily["attempts"].sum() > 0
    _, base = run("P0", per_day=120, grounded=grounded)
    assert np.allclose(res.daily["road_cost"][10:25], base.daily["road_cost"][10:25])
    assert res.daily["road_cost"][10:25].sum() > 0               # requests are still served by road


def test_no_leakage_from_future_hours():
    states = np.ones((DAYS, 24), np.int8)
    changed = states.copy()
    changed[:, 10:] = 0                       # rewrite the current hour (10:00) and everything after
    demand, a = run("P1", per_day=90, states=states)
    _, b = run("P1", per_day=90, states=changed)
    early = demand.arrive < 10 * 60 + 20      # before any abort outcome of that hour can feed back
    first = lambda r: [x.split(";")[0] for x, e in zip(r.shipments["reason"], early) if e]
    assert any("drone" in x for x in first(a))
    assert first(a) == first(b)


def test_launch_into_closed_hour_aborts():
    states = np.ones((DAYS, 24), np.int8)
    states[:, 10] = 0                                             # persistence cannot see this coming
    demand, res = run("P1", per_day=90, states=states)
    assert res.summary["abort_weather"] > 0


def test_fairness_and_reproducibility():
    a, _ = run("P1", record=False)
    b, _ = run("P3", record=False)
    assert np.array_equal(a.arrive, b.arrive) and np.array_equal(a.abort_u, b.abort_u)
    assert ledger_digest(run("P2")[1]) == ledger_digest(run("P2")[1])
    assert ledger_digest(run("P2")[1]) != ledger_digest(run("P2", seed=5)[1])


def test_urgent_only_never_flies_standard_parcels():
    demand, res = run("P3", per_day=240)
    assert not ((res.shipments["mode"] == 2) & ~demand.urgent).any()


def test_runs_anyway_costs_more_than_cancel():
    _, cancel = run("P0", per_day=10)
    _, anyway = run("P0", per_day=10, road=load_road(empty_departure="runs_anyway"))
    assert anyway.summary["road_cost"] > cancel.summary["road_cost"]


def test_road_capacity_shortage_produces_failures_not_free_capacity():
    _, res = run("P0", per_day=240, road=load_road(vans=0, couriers=1))
    assert res.summary["failed_not_dispatched"] > 0


@pytest.mark.parametrize("per_day", [60, 240])
def test_a_batch_promise_is_not_broken_by_later_parcels(per_day):
    road = load_road(vans=50)                         # enough vans that no departure is carried over
    demand, res = run("P0", per_day=per_day, road=road)
    deadline = np.where(demand.urgent, demand.arrive + road.urgent_deadline,
                        np.minimum(demand.arrive + road.standard_deadline, road.standard_cap))
    promised = np.array([r == "batch_on_time" for r in res.shipments["reason"]])
    assert promised.any()
    assert (res.shipments["delivered"][promised] <= deadline[promised] + 1e-9).all()


@pytest.mark.parametrize("policy", ["P1", "P3"])
def test_road_reconciliation_when_no_hour_is_flyable(policy):
    """Nothing can fly, so nothing is avoided: road cost must equal the road-only baseline exactly.

    P2 is excluded on purpose: by definition it also chooses between van and courier on expected cost,
    so it departs from the road-only rule even without drones (disclosed in the limitations).
    """
    closed = np.zeros((DAYS, 24), np.int8)
    _, p0 = run("P0", 0, per_day=120, states=closed)
    _, res = run(policy, 2, per_day=120, states=closed)
    assert res.summary["attempts"] == 0
    assert res.ledger.road_total() == p0.ledger.road_total() == res.ledger.total()


@pytest.mark.parametrize("policy", ["P1", "P2", "P3"])
def test_road_and_drone_lines_partition_the_total(policy):
    _, res = run(policy, 2, per_day=120)
    assert res.ledger.road_total() + res.ledger.total("drone_attempt") == pytest.approx(res.ledger.total())
