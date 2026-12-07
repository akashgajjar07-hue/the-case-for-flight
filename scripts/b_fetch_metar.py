"""Stage B1: 2019-2025 for both stations, one request per station-year, cached and hashed."""
from caseforflight import config
from caseforflight.checkpoint import Registry, ROOT, unit_id
from caseforflight.fetch import fetch_metar, manifest_rows

config.verify_frozen()
registry = Registry()
for station in ("OMAA", "OMAL"):
    for year in config.raw("protocol")["weather_years"]:
        uid = unit_id("fetch", f"{station}-{year}", None, "", "iem-v1")
        if registry.valid(uid):
            print("cached", station, year)
            continue
        path = fetch_metar(station, (year, 1, 1), (year + 1, 1, 1), str(year))
        registry.record(uid, "fetch", path)
        print(station, year, manifest_rows()[str(path.relative_to(ROOT))]["row_count"], flush=True)
