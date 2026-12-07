"""IEM METAR acquisition (spec v0.3 §4.2): paced, cached, hashed, manifest-recorded."""
from __future__ import annotations

import csv
import io
import time
from pathlib import Path

import requests

from .checkpoint import ROOT, atomic_write, sha256_bytes, sha256_file, utcnow

IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
MANIFEST = ROOT / "data" / "manifests" / "manifest.csv"
FIELDS = ["dataset_id", "publisher", "exact_url", "fetched_at_utc", "version", "licence", "years",
          "fields", "units", "row_count", "byte_count", "sha256", "quality_notes", "raw_path",
          "derived_path"]
IEM_LICENCE = "Iowa Environmental Mesonet public archive; cite IEM"
_last_request = [0.0]


def metar_url(station: str, start: tuple[int, int, int], end: tuple[int, int, int]) -> str:
    return (f"{IEM}?station={station}&data=all"
            f"&year1={start[0]}&month1={start[1]}&day1={start[2]}"
            f"&year2={end[0]}&month2={end[1]}&day2={end[2]}"
            "&tz=Etc/UTC&format=onlycomma&latlon=yes&elev=yes&missing=M&trace=T"
            "&direct=no&report_type=3&report_type=4")


def manifest_rows() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    with open(MANIFEST, newline="") as fh:
        return {r["raw_path"]: r for r in csv.DictReader(fh)}


def record_manifest(row: dict) -> None:
    rows = manifest_rows()
    rows[row["raw_path"]] = {k: row.get(k, "") for k in FIELDS}
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    for key in sorted(rows):
        w.writerow(rows[key])
    atomic_write(MANIFEST, buf.getvalue())


def get(url: str, retries: int = 3, pace: float = 6.0, timeout: int = 300) -> bytes:
    for attempt in range(retries + 1):
        wait = pace - (time.monotonic() - _last_request[0])
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.monotonic()
        try:
            resp = requests.get(url, timeout=timeout, headers={"User-Agent": "research-client/1.0"})
            resp.raise_for_status()
            return resp.content
        except requests.RequestException:
            if attempt == retries:
                raise
            time.sleep(15 * (attempt + 1))
    raise RuntimeError("unreachable")


def fetch_metar(station: str, start, end, label: str) -> Path:
    """Fetch one station window. A cached file whose hash matches the manifest is never refetched."""
    path = ROOT / "data" / "raw" / "metar" / f"{station}_{label}.csv"
    rel = str(path.relative_to(ROOT))
    row = manifest_rows().get(rel)
    if path.exists() and row and row["sha256"] == sha256_file(path):
        return path
    url = metar_url(station, start, end)
    data = get(url)
    text = data.decode("utf-8", "replace")
    header = text.split("\n", 1)[0]
    if not header.startswith("station,valid"):
        raise RuntimeError(f"unexpected IEM response for {station} {label}: {header[:120]}")
    atomic_write(path, data)
    record_manifest({
        "dataset_id": f"METAR-{station}-{label}", "publisher": "Iowa Environmental Mesonet",
        "exact_url": url, "fetched_at_utc": utcnow(), "version": "asos.py", "licence": IEM_LICENCE,
        "years": label, "fields": header.replace(",", " "),
        "units": "UTC; tmpf F; sknt kt; vsby statute mi",
        "row_count": max(text.strip().count("\n"), 0), "byte_count": len(data),
        "sha256": sha256_bytes(data), "quality_notes": "IEM applies little QC",
        "raw_path": rel, "derived_path": "",
    })
    return path
