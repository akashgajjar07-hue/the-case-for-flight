"""METAR decoding (spec v0.3 §4.2). Missing information is never treated as favourable."""
from __future__ import annotations

import re
from dataclasses import dataclass

KT_TO_MS = 0.514444
MI_TO_KM = 1.609344
CENSOR_KM = 10.0
CENSOR_MI = 6.21

_TREND = re.compile(r"\s(?:NOSIG|BECMG|TEMPO|RMK)\b.*$", re.S)
_WIND = re.compile(r"(?<![A-Z0-9/])(\d{3}|VRB|///)(\d{2,3}|//)(G(\d{2,3}|//))?(KT|MPS)(?![A-Z0-9])")
_VIS = re.compile(r"^(\d{4})(?:NDV|N|NE|E|SE|S|SW|W|NW)?$")
_PHEN = "DZ|RA|SN|SG|IC|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS"
_WX = re.compile(rf"^(\+|-|VC)?(MI|PR|BC|DR|BL|SH|TS|FZ)?((?:{_PHEN})*)$")


def f_to_c(f: float) -> float:
    return (f - 32.0) * 5.0 / 9.0


@dataclass(frozen=True)
class Weather:
    intensity: str      # '', '+', '-'
    vicinity: bool
    descriptor: str
    phenomena: tuple[str, ...]

    @property
    def categories(self) -> frozenset[str]:
        p = set(self.phenomena)
        cats = set()
        if p & {"DU", "SA", "DS", "SS", "PO"}:
            cats.add("dust")
        if self.descriptor == "TS":
            cats.add("thunder")
        if p & {"FG", "BR"}:
            cats.add("fog_mist")
        if "HZ" in p:
            cats.add("haze")
        if self.descriptor == "SH" or p & {"RA", "DZ", "GR", "GS", "SN", "SG", "PL", "UP"}:
            cats.add("precip")
        return frozenset(cats)


def parse_weather(token: str) -> Weather | None:
    m = _WX.match(token)
    if not m or not (m.group(2) or m.group(3)):
        return None
    lead = m.group(1) or ""
    phen = tuple(re.findall(_PHEN, m.group(3) or ""))
    return Weather("" if lead == "VC" else lead, lead == "VC", m.group(2) or "", phen)


@dataclass(frozen=True)
class Report:
    wind_ms: float | None
    gust_ms: float | None          # effective gust used for the envelope
    gust_status: str               # present | not_reported | missing
    vis_km: float | None
    vis_censored: bool
    temp_c: float | None
    weather: tuple[Weather, ...]
    decoded: bool


def _missing(value) -> bool:
    return value is None or str(value).strip() in ("", "M", "nan", "NaN")


def body_of(metar: str) -> str:
    """The observed part of a report: trend forecasts and remarks are removed."""
    return _TREND.sub("", " " + metar.strip().rstrip("=")).strip()


def parse_report(metar: str, tmpf=None, vsby=None, wxcodes=None) -> Report:
    body = "" if _missing(metar) else body_of(str(metar))
    if " NIL" in f" {body} " or not body:
        return Report(None, None, "missing", None, False, None, (), False)
    tokens = body.split()

    wind = gust = None
    status = "missing"
    m = _WIND.search(body)
    if m and m.group(1) != "///" and m.group(2) != "//":
        factor = KT_TO_MS if m.group(5) == "KT" else 1.0
        wind = round(int(m.group(2)) * factor, 2)
        if m.group(3) is None:
            gust, status = wind, "not_reported"      # labelled assumption
        elif m.group(4) != "//":
            gust, status = round(int(m.group(4)) * factor, 2), "present"

    vis, censored = None, False
    metres = [int(x.group(1)) for t in tokens[1:] if (x := _VIS.match(t))]
    if "CAVOK" in tokens:
        vis, censored = CENSOR_KM, True
    elif metres:
        low = min(metres)
        if low >= 9999:
            vis, censored = CENSOR_KM, True
        else:
            vis = round(low / 1000.0, 2)
    elif not _missing(vsby):
        if float(vsby) >= CENSOR_MI:
            vis, censored = CENSOR_KM, True
        else:
            vis = round(float(vsby) * MI_TO_KM, 2)

    temp = None if _missing(tmpf) else round(f_to_c(float(tmpf)), 2)

    source = str(wxcodes).split() if not _missing(wxcodes) else tokens[2:]
    weather = tuple(w for t in source if (w := parse_weather(t)))

    decoded = any(v is not None for v in (wind, vis, temp))
    return Report(wind, gust, status, vis, censored, temp, weather, decoded)
