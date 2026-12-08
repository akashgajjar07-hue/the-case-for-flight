"""Gate 1: the courier time-cost boundary. Default 0 keeps the published baseline unchanged."""
from pathlib import Path

import pytest

from caseforflight.runner import run_unit

LANES = Path(__file__).resolve().parents[2] / "data" / "interim" / "lanes.json"

UNIT = dict(archetype="dispersed_industrial", demand=60, weather="observed", envelope="conservative",
            grounding=0, policy="P3", n=2, seed=0, days=20)


def test_fifteen_extra_minutes_at_fifty_per_hour():
    assert round(15 / 60 * 50, 2) == 12.50


@pytest.mark.skipif(not LANES.exists(), reason="built road lanes are local only (as for the pipeline tests)")
def test_extra_courier_minutes_reprice_every_courier_trip_and_nothing_else():
    _, old = run_unit(UNIT)
    _, new = run_unit(UNIT, param_overrides={"courier_extra_min": 15})
    trips = old.summary["dedicated_trips"] + old.summary["fallbacks"]
    assert trips > 0
    assert new.summary["dedicated_trips"] + new.summary["fallbacks"] == trips
    assert new.summary["operating_cost"] - old.summary["operating_cost"] == \
        pytest.approx(trips * 12.50, abs=1e-6)
