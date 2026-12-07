"""Stage B5: graph the clip, sample anonymised lanes, publish distributions only."""
import resource
import sys
import time

import numpy as np

from caseforflight import config
from caseforflight.checkpoint import ROOT, write_json
from caseforflight.geography import build_graph, haversine_km, paths_from
from caseforflight.lanes import LANES

config.verify_frozen()
road = config.raw("road")["geography"]
detour = config.assumptions().base("detour")
t0 = time.time()
pbf = ROOT / "data" / "raw" / "osm" / "gcc-states-261206.osm.pbf"
lon, lat, dist, tmin = build_graph(str(pbf), road["emirate_clip_bbox"], road["default_speed_kmh"])
print(f"graph nodes={len(lon):,} edges={dist.nnz:,} in {time.time() - t0:.0f}s", flush=True)

internal, public = {}, {}


def spread(values):
    q = np.percentile(values, [0, 25, 50, 75, 100])
    return {k: round(float(v), 1) for k, v in zip(("min", "p25", "median", "p75", "max"), q)}


for k, (name, spec) in enumerate(road["archetypes"].items()):
    rng = np.random.default_rng([road["lane_seed"], k])
    x0, y0, x1, y1 = spec["zone_bbox"]
    zone = np.flatnonzero((lon >= x0) & (lon <= x1) & (lat >= y0) & (lat <= y1))
    lo, hi = spec["lane_km"]
    for _ in range(50):
        hub = int(rng.choice(zone))
        km, _ = paths_from(dist, tmin, hub)
        ok = zone[(km[zone] >= lo) & (km[zone] <= hi)]
        if len(ok) >= 200:
            break
    else:
        sys.exit(f"no suitable hub for {name}")
    nodes = [hub] + [int(i) for i in rng.choice(ok, road["facilities_per_archetype"], replace=False)]
    K = np.zeros((len(nodes), len(nodes)))
    M = np.zeros_like(K)
    for i, a in enumerate(nodes):
        km, mins = paths_from(dist, tmin, a)
        K[i] = km[nodes]
        M[i] = mins[nodes]
    assert np.isfinite(K).all() and np.isfinite(M).all()
    geo = haversine_km(lon[hub], lat[hub], lon[nodes[1:]], lat[nodes[1:]])
    internal[name] = {"km": K.round(3).tolist(), "minutes": M.round(3).tolist(),
                      "geodesic_km": geo.round(3).tolist(), "source": "osm"}
    L_R, L_A = K[0, 1:], geo * detour
    public[name] = {"label": spec["label"], "lanes": len(geo), "road_km": spread(L_R),
                    "drone_km": spread(L_A), "road_over_drone": spread(L_R / L_A),
                    "free_flow_min": spread(M[0, 1:])}
    print(name, public[name])

peak_gb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9   # bytes on macOS
write_json(LANES, internal, indent=None)
write_json(ROOT / "data" / "processed" / "lane_distributions.json", {
    "source": "osm", "attribution": "Road data (c) OpenStreetMap contributors, ODbL 1.0",
    "snapshot": "2026-12-06", "detour_factor_class_D": detour,
    "graph_nodes": int(len(lon)), "graph_edges": int(dist.nnz),
    "build_seconds": round(time.time() - t0), "peak_ram_gb": round(peak_gb, 2), "archetypes": public})
print(f"peak RAM {peak_gb:.2f} GB")
