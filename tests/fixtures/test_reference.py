"""v1.1 §6 reference fixtures."""
import datetime as dt

import numpy as np
import pytest

from caseforflight import availability as av
from caseforflight import economics as ec
from caseforflight import verdicts as vd
from caseforflight.costs import CostLedger
from caseforflight.metar import KT_TO_MS, MI_TO_KM, f_to_c, parse_report

AED = dict(abs=0.01)
R, T, I, OPEX = 0.10, 5, 200_000, 60_000
G = ec.net_saving(60, 18, 1 / 12, 60)


def f7():
    v = ec.volume_chain(3990, 0.8, 1.0, 7008, 1 / 12)
    s = v.attempts * 60 - v.attempts * 18 - v.fallbacks * 60
    return v, s


def test_F1_factors():
    assert ec.crf(R, T) == pytest.approx(0.263797, abs=1e-6)
    assert ec.annuity_factor(R, T) == pytest.approx(3.790787, abs=1e-6)


def test_F2_annual_fixed():
    assert ec.investment(1, 120_000, 80_000) == I
    assert ec.annual_fixed(1, I, OPEX, R, T) == pytest.approx(112_759.50, **AED)


def test_F3_expected_cost_and_saving():
    assert ec.expected_drone_cost(18, 1 / 12, 60) == pytest.approx(23.0, **AED)
    assert G == pytest.approx(37.0, **AED)


def test_F4_break_even():
    e = ec.break_even_e(ec.annual_fixed(1, I, OPEX, R, T), 0.8, 1.0, G)
    assert e == pytest.approx(3809.44, **AED)
    assert e * 0.8 == pytest.approx(3047.55, **AED)


def test_F5_standard_parcel_on_running_batch():
    assert ec.net_saving(2, 18, 1 / 12, 60) == pytest.approx(-21.0, **AED)


def test_F6_batch_accounting():
    assert 60 + 10 * 2 == 80
    assert ec.batch_avoided_cost(10, 1, 60, 2) == 2
    assert ec.batch_avoided_cost(10, 10, 60, 2, "cancel") == 80
    assert ec.batch_avoided_cost(10, 10, 60, 2, "runs_anyway") == 20


def test_F7_volumes_and_npv():
    v, s = f7()
    assert (v.attempts, v.completions, v.fallbacks) == pytest.approx((3192, 2926, 266), **AED)
    assert v.attempts * 60 == pytest.approx(191_520, **AED)
    assert v.attempts * 18 == pytest.approx(57_456, **AED)
    assert v.fallbacks * 60 == pytest.approx(15_960, **AED)
    assert s == pytest.approx(118_104.00, **AED)
    assert s - OPEX == pytest.approx(58_104.00, **AED)
    assert ec.delta_npv(1, I, OPEX, R, T, s) == pytest.approx(20_259.87, **AED)


@pytest.mark.parametrize("days,expected", [(30, 11_435.17), (122, -15_627.27), (186, -34_453.31)])
def test_F8_grounding_fixture_only_shortcut(days, expected):
    _, s = f7()
    years = ec.grounding_shortcut(s, T, days)
    assert ec.delta_npv(1, I, OPEX, R, T, years) == pytest.approx(expected, **AED)


def test_F9_capacity():
    k = ec.capacity(1, 12 * 365 * 0.8, 30)
    assert k == pytest.approx(7008)
    assert f7()[0].utilisation == pytest.approx(0.4555, abs=5e-5)


def test_F10_overflow():
    v = ec.volume_chain(10_000, 0.8, 1.0, 7008, 1 / 12)
    assert (v.requested, v.attempts, v.overflow) == pytest.approx((8000, 7008, 992))


def test_F11_no_drones():
    assert ec.investment(0, 120_000, 80_000) == 0
    assert ec.annual_fixed(0, 0, OPEX, R, T) == 0
    assert ec.delta_npv(0, 0, OPEX, R, T, 12345) == 0


def test_F12_zero_rate():
    fixed = ec.annual_fixed(1, I, OPEX, 0, T)
    assert fixed == pytest.approx(100_000, **AED)
    assert ec.break_even_e(fixed, 0.8, 1.0, G) == pytest.approx(3378.38, **AED)


def test_F13_salvage():
    pv_net = I - 20_000 / 1.1 ** 5
    assert pv_net == pytest.approx(187_581.57, **AED)
    assert ec.annual_fixed(1, I, 0, R, T, salvage=20_000) == pytest.approx(49_483.55, **AED)


def test_F14_weather_bounds():
    assert 70 / 90 == pytest.approx(0.7778, abs=5e-5)
    assert (70 / 100, 80 / 100) == (0.7, 0.8)


def test_F15_rates():
    requests, attempts, fallbacks, late = 100, 25, 5, 2
    assert (fallbacks / requests, fallbacks / attempts) == (0.05, 0.2)
    assert (requests - late) / requests == 0.98


def test_F16_units():
    assert 20 * KT_TO_MS == pytest.approx(10.2889, abs=5e-5)
    assert f_to_c(104) == pytest.approx(40.0)
    assert 6.21 * MI_TO_KM == pytest.approx(9.994, abs=5e-4)
    r = parse_report("OMAA 010000Z 00000KT 20/10 Q1010", tmpf=68, vsby=6.21)
    assert r.vis_censored and r.vis_km == 10.0


def test_F17_zero_demand():
    v = ec.volume_chain(0, 0.8, 1.0, 7008, 1 / 12)
    assert v.attempts == 0
    assert ec.delta_npv(1, I, OPEX, R, T, 0.0) == pytest.approx(-427_447.21, **AED)


# F18 (DES reconciliation) lives in tests/reconcile/test_reconcile.py


def _calendar(nested: bool):
    """365 days x 12 operating hours; 876 weather-blocked hours; 122-day grounding from 1 March."""
    dates = [dt.date(2023, 1, 1) + dt.timedelta(d) for d in range(365)]
    grounded = np.repeat(av.grounded_days(dates, 122)[:, None], 12, axis=1)
    passing = np.ones((365, 12), dtype=bool)
    pool = np.argwhere(grounded) if nested else np.argwhere(~grounded)
    for d, h in pool[:876]:
        passing[d, h] = False
    return passing, grounded, av.open_mask(passing, grounded)


def test_F19_nested_overlap():
    _, _, open_ = _calendar(nested=True)
    assert (~open_).sum() == 1464
    assert av.open_share(open_) == pytest.approx(0.6658, abs=5e-5)


def test_F20_disjoint_overlap():
    _, _, open_ = _calendar(nested=False)
    assert (~open_).sum() == 2340
    assert av.open_share(open_) == pytest.approx(0.4658, abs=5e-5)


def test_F21_opportunities_from_calendar_only():
    _, _, open_ = _calendar(nested=True)
    r = 3990 * av.open_share(open_) * 1.0      # uniform arrivals over the 4,380 operating hours
    assert r == pytest.approx(2656.36, **AED)


def test_F22_fleet_capacity_from_calendar():
    _, _, open_ = _calendar(nested=True)
    _, h_fly = av.demand_and_supply(open_)
    assert h_fly == 2916
    assert ec.capacity(2, h_fly, 30) == pytest.approx(11_664)


def test_F23_verdict_exhaustiveness():
    assert vd.group_verdict([vd.INVEST] * 3) == vd.CONDITIONALLY_POSITIVE
    assert vd.group_verdict([vd.NO_GAIN] * 3) == vd.ROAD_WINS
    assert vd.group_verdict([vd.NO_FEASIBLE] * 3) == vd.INFEASIBLE_SERVICE
    assert vd.group_verdict([vd.INVEST, vd.NO_GAIN, vd.NO_FEASIBLE]) == vd.INSUFFICIENT_EVIDENCE
    assert vd.decide([(1, 0.004, True)]) == (vd.NO_GAIN, 0)


def test_F24_cost_line_uniqueness():
    led = CostLedger()
    led.trip("b1", "batch_departure", 60, 50, 600, 660, parcels=3, h=2)
    led.trip("f1", "fallback_trip", 60, 50, 1185, 1215)
    kinds = [x.kind for x in led.lines]
    assert kinds.count("batch_departure") == 1 and kinds.count("handling") == 3
    assert kinds.count("fallback_trip") == 1 and kinds.count("dedicated_trip") == 0
    assert led.total("overtime_premium") == pytest.approx(6.25)
    assert led.total() == pytest.approx(60 + 6 + 60 + 6.25)
    with pytest.raises(ValueError):
        led.trip("f1", "dedicated_trip", 60, 50, 1185, 1215)


def test_L1_legacy_arithmetic_only():
    assert 112_759.4962 / (0.8 * 25) == pytest.approx(5637.97, **AED)
