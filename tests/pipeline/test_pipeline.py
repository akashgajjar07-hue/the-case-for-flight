"""Calendars, runner, sensitivity and web export on real derived data.

These need the anonymised lane matrix built locally from OpenStreetMap, so they are skipped where it is absent.
"""
import functools
import json

import numpy as np
import pytest

from caseforflight import calendars, export, runner, sensitivity
from caseforflight.checkpoint import ROOT

pytestmark = pytest.mark.skipif(not (ROOT / "data" / "interim" / "lanes.json").exists(),
                                reason="lane matrix not built in this checkout")
UNIT = dict(archetype="dispersed_industrial", demand=30, weather="permuted", envelope="conservative",
            grounding=30, policy="P2", n=1, seed=1, days=20)


def test_calendars_share_one_availability_source():
    states = calendars.weather_calendar("OMAL", 2024, "conservative")
    assert states.shape == (365, 24)
    open_ = calendars.operating_calendar(states, 2024, 0)
    grounded = calendars.operating_calendar(states, 2024, 122)
    bound = calendars.operating_calendar(states, 2024, 0, unknown_as_pass=True)
    assert grounded.sum() < open_.sum() <= bound.sum()


def test_runner_writes_a_ledger_that_reproduces_its_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "LEDGERS", tmp_path)
    path, summary = runner.save_unit(UNIT)
    z = np.load(path)
    assert z["line_amount"].sum() == pytest.approx(summary["operating_cost"])
    assert json.loads((tmp_path / f"{runner.name_of(UNIT)}.json").read_text()) == json.loads(json.dumps(summary))
    assert runner.save_unit(UNIT)[1]["digest"] == summary["digest"]


def test_one_at_a_time_sensitivity_orders_by_swing():
    years = tuple(runner.included_years()["OMAL"])
    result = sensitivity.one_at_a_time("dispersed_industrial", "OMAL", years)
    swings = [r["swing"] for r in result["inputs"]]
    assert swings == sorted(swings, reverse=True) and swings[0] > 0
    joint = sensitivity.joint("dispersed_industrial", "OMAL", years, [r["input"] for r in result["inputs"][:3]])
    assert sum(joint["counts"].values()) == joint["combinations"] > 0


@pytest.mark.skipif(not (ROOT / "results" / "des" / "summary" / "recompute.json").exists(), reason="no results")
def test_web_export_is_complete_and_offers_only_computed_cells(tmp_path, monkeypatch):
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite><testcase classname="tests.fixtures.test_reference" name="test_F1_x"/></testsuite>')
    monkeypatch.setattr(export, "OUT", tmp_path / "data")
    monkeypatch.setattr(export, "fixtures_report", functools.partial(export.fixtures_report, str(junit)))
    export.build()
    files = {p.name: json.loads(p.read_text()) for p in (tmp_path / "data").glob("*.json")}
    assert len(files) == 7
    executed = files["des.json"]["design"]["executed_capacities"]
    assert {c["n"] for c in files["des.json"]["cells"]} <= set(executed)
    assert len(files["decide.json"]["rows"]) == 2592
    assert files["method.json"]["tests"]["fixtures"] == [{"id": "F1", "status": "passed"}]
    text = json.dumps(files)
    assert '"lat"' not in text and '"lon"' not in text
