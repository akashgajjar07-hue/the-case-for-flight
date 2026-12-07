"""Data acquisition and road-graph building, without any network access."""
import numpy as np
import pytest
import requests

from caseforflight import config, fetch, geography


class Reply:
    def __init__(self, content, status=200):
        self.content, self.status = content, status

    def raise_for_status(self):
        if self.status != 200:
            raise requests.HTTPError(str(self.status))


@pytest.fixture
def offline(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "ROOT", tmp_path)
    monkeypatch.setattr(fetch, "MANIFEST", tmp_path / "data" / "manifests" / "manifest.csv")
    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    return tmp_path


def test_metar_is_cached_by_hash_and_recorded(offline, monkeypatch):
    calls = []
    body = b"station,valid,metar\nOMAA,2024-01-01 00:00,OMAA 010000Z\n"
    monkeypatch.setattr(fetch.requests, "get", lambda url, **kw: calls.append(url) or Reply(body))
    path = fetch.fetch_metar("OMAA", (2024, 1, 1), (2024, 1, 2), "sample")
    assert path.read_bytes() == body and "report_type=3&report_type=4" in calls[0]
    assert fetch.fetch_metar("OMAA", (2024, 1, 1), (2024, 1, 2), "sample") == path and len(calls) == 1
    assert fetch.manifest_rows()["data/raw/metar/OMAA_sample.csv"]["row_count"] == "1"


def test_a_non_data_response_is_rejected_and_errors_retry(offline, monkeypatch):
    monkeypatch.setattr(fetch.requests, "get", lambda url, **kw: Reply(b"<html>busy</html>"))
    with pytest.raises(RuntimeError):
        fetch.fetch_metar("OMAL", (2024, 1, 1), (2024, 1, 2), "bad")
    attempts = []
    monkeypatch.setattr(fetch.requests, "get", lambda url, **kw: attempts.append(1) or Reply(b"", 503))
    with pytest.raises(requests.HTTPError):
        fetch.get("https://example.invalid", retries=2)
    assert len(attempts) == 3


OSM = """<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6">
  <node id="1" lat="10.000" lon="10.000"/><node id="2" lat="10.000" lon="10.010"/>
  <node id="3" lat="10.010" lon="10.010"/><node id="4" lat="10.020" lon="10.010"/>
  <way id="1"><nd ref="1"/><nd ref="2"/><tag k="highway" v="residential"/></way>
  <way id="2"><nd ref="2"/><nd ref="3"/><tag k="highway" v="primary"/><tag k="maxspeed" v="60"/></way>
  <way id="3"><nd ref="3"/><nd ref="4"/><tag k="highway" v="primary"/><tag k="oneway" v="yes"/></way>
  <way id="4"><nd ref="1"/><nd ref="3"/><tag k="highway" v="residential"/><tag k="access" v="private"/></way>
</osm>
"""


def test_graph_drops_private_roads_and_dead_end_one_ways(tmp_path):
    path = tmp_path / "toy.osm"
    path.write_text(OSM)
    lon, lat, km, minutes = geography.build_graph(str(path), (9, 9, 11, 11), {"residential": 30, "primary": 70})
    assert len(lon) == 3                      # node 4 is reachable but cannot return
    dist, mins = geography.paths_from(km, minutes, int(np.argmin(lon)))
    far = int(np.argmax(lat))
    assert dist[far] == pytest.approx(1.095 + 1.112, abs=0.01)
    assert mins[far] == pytest.approx(1.095 / 30 * 60 + 1.112 / 60 * 60, abs=0.02)


def test_speed_tags():
    assert geography.parse_speed("50 mph", 30) == pytest.approx(80.467, abs=0.01)
    assert geography.parse_speed("signals", 30) == geography.parse_speed("999", 30) == 30


def test_a_second_freeze_is_refused():
    assert len(config.verify_frozen()) == 16
    with pytest.raises(RuntimeError, match="already frozen"):
        config.freeze()
