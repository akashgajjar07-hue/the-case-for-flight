"""v1.1 §7.2 weather boundaries and parser golden tests."""
import datetime as dt

import pandas as pd
import pytest

from caseforflight.metar import Report, body_of, parse_report, parse_weather
from caseforflight.weather_states import (decode_frame, hour_state, hourly_states, load_envelopes)

ENV = load_envelopes()
C, P = ENV["conservative"], ENV["permissive"]


def rep(wind=3.0, gust=3.0, status="not_reported", vis=10.0, temp=25.0, wx=()):
    return Report(wind, gust, status, vis, vis >= 10 if vis else False, temp,
                  tuple(parse_weather(t) for t in wx), True)


def state(env, **kw):
    return hour_state([rep(**kw)], env)[0]


@pytest.mark.parametrize("env,temp,expected", [
    (C, 5.00, "pass"), (C, 4.99, "block"), (C, 40.00, "pass"), (C, 40.01, "block"),
    (P, 0.00, "pass"), (P, -0.01, "block"), (P, 46.00, "pass"), (P, 46.01, "block")])
def test_temperature_boundaries(env, temp, expected):
    assert state(env, temp=temp) == expected


def test_fahrenheit_sourced_threshold():
    r = parse_report("OMAA 010800Z 18005KT CAVOK 40/20 Q1000", tmpf=104.0, vsby=6.21)
    assert r.temp_c == 40.0 and hour_state([r], C)[0] == "pass"


@pytest.mark.parametrize("env", [C, P])
def test_wind_and_gust_boundaries(env):
    w, g = env["wind_max_ms"], env["gust_max_ms"]
    assert state(env, wind=w, gust=w) == "pass"
    assert state(env, wind=w + 0.01, gust=w + 0.01) == "block"
    assert state(env, gust=g, status="present") == "pass"
    assert state(env, gust=g + 0.01, status="present") == "block"


def test_visibility_boundaries():
    assert state(C, vis=5.00) == "pass" and state(C, vis=4.99) == "block"
    assert state(P, vis=3.00) == "pass" and state(P, vis=2.99) == "block"
    assert state(C, vis=10.0) == "pass" and state(P, vis=10.0) == "pass"
    assert state(C, vis=None) == "unknown"


@pytest.mark.parametrize("code,cons,perm", [
    ("TS", "block", "block"), ("VCTS", "block", "pass"), ("FG", "block", "block"),
    ("BR", "block", "pass"), ("+DU", "block", "block"), ("DS", "block", "block"),
    ("SS", "block", "block"), ("VCSS", "block", "block"), ("SA", "block", "pass"),
    ("DU", "block", "pass"), ("+RA", "block", "block"), ("-RA", "block", "pass"),
    ("RA", "block", "block"), ("HZ", "block", "pass"), ("BCFG", "block", "block"),
    ("-TSRA", "block", "block"), ("VCSH", "block", "pass")])
def test_weather_codes(code, cons, perm):
    assert (state(C, wx=(code,)), state(P, wx=(code,))) == (cons, perm)


def test_haze_with_low_visibility_blocks_permissive():
    assert state(P, wx=("HZ",), vis=2.5) == "block"


def test_gust_present_not_reported_missing():
    a = parse_report("OMAA 010800Z 31015G27KT 9999 30/20 Q1000", tmpf=86, vsby=6.21)
    assert (a.gust_status, a.wind_ms, a.gust_ms) == ("present", 7.72, 13.89)
    b = parse_report("OMAA 010800Z 31015KT 9999 30/20 Q1000", tmpf=86, vsby=6.21)
    assert (b.gust_status, b.gust_ms) == ("not_reported", b.wind_ms)
    c = parse_report("OMAA 010800Z /////KT 9999 30/20 Q1000", tmpf=86, vsby=6.21)
    assert (c.gust_status, c.wind_ms) == ("missing", None)
    assert hour_state([c], C)[0] == "unknown"


def test_vrb_and_mps():
    assert parse_report("OMAA 010800Z VRB02KT CAVOK", tmpf=70).wind_ms == 1.03
    assert parse_report("OMAA 010800Z 12006MPS CAVOK", tmpf=70).wind_ms == 6.0


def test_cavok_and_9999_are_censored():
    for m in ("OMAA 010800Z 18005KT CAVOK 20/10", "OMAA 010800Z 18005KT 9999 FEW030 20/10"):
        r = parse_report(m, tmpf=68, vsby=6.21)
        assert (r.vis_km, r.vis_censored) == (10.0, True)


def test_trend_forecast_is_not_an_observation():
    m = "OMAL 120416Z 20013KT 7000 SCT009 24/22 Q1019 BECMG 30030KT TEMPO 0400 +TSRA"
    r = parse_report(m, tmpf=75.2, vsby=4.35)
    assert (r.wind_ms, r.vis_km, r.weather) == (6.69, 7.0, ())
    assert "BECMG" not in body_of(m)


def test_raw_metres_preferred_over_rounded_miles():
    r = parse_report("OMAL 132300Z 33006KT 3000 BR BKN004 19/18", tmpf=66.2, vsby=1.86, wxcodes="BR")
    assert r.vis_km == 3.0                      # 1.86 mi would give 2.99 km and flip permissive


def test_recent_weather_is_not_present_weather():
    r = parse_report("OMAL 120439Z 27013KT 8000 FEW010 22/20 RESHRA", tmpf=71.6, vsby=4.97)
    assert r.weather == ()


def test_nil_report_is_unknown():
    r = parse_report("OMAA 010800Z NIL", tmpf="M", vsby="M")
    assert not r.decoded and hour_state([r], C)[0] == "unknown"


def test_required_field_missing_everywhere_is_unknown():
    assert state(C, temp=None) == "unknown"
    assert hour_state([], C) == ("unknown", ["stale"])


def _frame(items):
    return pd.DataFrame([{"station": "OMAA", "valid": v, "metar": m, "tmpf": 77.0, "vsby": 6.21,
                          "wxcodes": "M"} for v, m in items])


def _states(items, start, hours=1):
    rows, quality = decode_frame(_frame(items))
    return hourly_states(rows, start, start + dt.timedelta(hours=hours), ENV), quality


OK = "OMAA 010000Z 18005KT CAVOK 25/10"
WINDY = "OMAA 010000Z 18030KT CAVOK 25/10"


def test_stale_boundary():
    start = dt.datetime(2024, 1, 1, 8)          # 08:00 GST = 04:00 UTC
    fresh, _ = _states([("2024-01-01 02:45", OK)], start)      # 75 minutes old
    stale, _ = _states([("2024-01-01 02:44", OK)], start)      # 76 minutes old
    assert fresh.state_conservative[0] == "pass"
    assert stale.state_conservative[0] == "unknown" and bool(stale.stale[0])


def test_conflicting_duplicate_takes_most_restrictive():
    start = dt.datetime(2024, 1, 1, 8)
    st, quality = _states([("2024-01-01 04:00", OK), ("2024-01-01 04:00", WINDY)], start)
    assert st.state_conservative[0] == "block" and bool(st.dup_conflict[0])
    assert quality["conflicting_duplicate_rows"] == 2


def test_identical_duplicates_collapse():
    _, quality = _states([("2024-01-01 04:00", OK)] * 3, dt.datetime(2024, 1, 1, 8))
    assert quality["identical_duplicates"] == 2


def test_future_reports_never_leak_backwards():
    start = dt.datetime(2024, 1, 1, 8)
    st, _ = _states([("2024-01-01 04:00", OK), ("2024-01-01 05:00", WINDY)], start, hours=1)
    assert st.state_conservative[0] == "pass"


def test_unreadable_gust_group_is_unknown_even_with_readable_wind():
    r = parse_report("OMAA 010800Z 31008G//KT 9999 30/20 Q1000", tmpf=86, vsby=6.21)
    assert (r.wind_ms, r.gust_status) == (4.12, "missing")
    assert hour_state([r], C) == ("unknown", ["missing_gust"])
