from hypothesis import given
from hypothesis import strategies as st

from caseforflight import verdicts as vd

ALL = {vd.INFEASIBLE_SERVICE, vd.ROAD_WINS, vd.CONDITIONALLY_POSITIVE, vd.INSUFFICIENT_EVIDENCE}
option = st.tuples(st.sampled_from([1, 2, 4]),
                   st.floats(-1e6, 1e6, allow_nan=False), st.booleans())


@given(st.lists(st.lists(option, min_size=1, max_size=3), min_size=1, max_size=30))
def test_every_group_gets_exactly_one_verdict(group):
    codes = [vd.decide(opts)[0] for opts in group]
    assert vd.group_verdict(codes) in ALL


@given(st.floats(-0.0049, 0.0049))
def test_zero_is_never_invest(value):
    assert vd.decide([(1, value, True)])[0] == vd.NO_GAIN


def test_ties_take_the_smaller_fleet():
    assert vd.decide([(2, 100.0, True), (1, 100.0, True)]) == (vd.INVEST, 1)


def test_infeasible_capacity_is_skipped():
    assert vd.decide([(1, 500.0, False), (2, 10.0, True)]) == (vd.INVEST, 2)


def test_mixed_feasibility_with_invest_is_insufficient():
    assert vd.group_verdict([vd.INVEST, vd.NO_FEASIBLE]) == vd.INSUFFICIENT_EVIDENCE
    assert vd.group_verdict([vd.NO_GAIN, vd.NO_FEASIBLE]) == vd.ROAD_WINS
