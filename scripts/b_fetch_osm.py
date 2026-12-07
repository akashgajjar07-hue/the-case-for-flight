"""Stage B5: download the pinned Geofabrik extract and verify its published MD5."""
import hashlib

import requests

from caseforflight.checkpoint import ROOT, sha256_file, utcnow
from caseforflight.fetch import record_manifest

URL = "https://download.geofabrik.de/asia/gcc-states/gcc-states-261206.osm.pbf"
PATH = ROOT / "data" / "raw" / "osm" / "gcc-states-261206.osm.pbf"
PATH.parent.mkdir(parents=True, exist_ok=True)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


expected = requests.get(URL + ".md5", timeout=60).text.split()[0]
if not PATH.exists() or md5(PATH) != expected:
    tmp = PATH.with_suffix(".tmp")
    with requests.get(URL, stream=True, timeout=600) as resp, open(tmp, "wb") as fh:
        resp.raise_for_status()
        for chunk in resp.iter_content(1 << 20):
            fh.write(chunk)
    tmp.replace(PATH)
assert md5(PATH) == expected, "MD5 mismatch"
record_manifest({
    "dataset_id": "OSM-GCC-261206", "publisher": "Geofabrik GmbH / OpenStreetMap contributors",
    "exact_url": URL, "fetched_at_utc": utcnow(), "version": "261206", "licence": "ODbL 1.0",
    "years": "snapshot 2026-12-06", "fields": "highway ways and nodes", "units": "WGS84",
    "row_count": "", "byte_count": PATH.stat().st_size, "sha256": sha256_file(PATH),
    "quality_notes": f"publisher MD5 verified {expected}", "raw_path": str(PATH.relative_to(ROOT)),
    "derived_path": "data/processed/lane_distributions.json",
})
print("OSM OK", PATH.stat().st_size, expected)
