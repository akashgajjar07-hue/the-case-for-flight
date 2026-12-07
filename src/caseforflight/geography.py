"""OSM drivable graph and anonymised lane geometry (spec v0.3 §5.6). No coordinates are exported."""
from __future__ import annotations

import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra


def haversine_km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, (lon1, lat1, lon2, lat2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


def parse_speed(value: str | None, default: float) -> float:
    if value:
        head = value.split()[0].split(";")[0]
        try:
            speed = float(head) * (1.609344 if "mph" in value else 1.0)
            if 5 <= speed <= 160:
                return speed
        except ValueError:
            pass
    return default


def build_graph(pbf: str, bbox, speeds: dict[str, float]):
    """Directed drivable graph inside bbox: (lon, lat, km matrix, minutes matrix), largest SCC."""
    import osmium

    lon_min, lat_min, lon_max, lat_max = bbox
    ids: dict[int, int] = {}
    lons, lats = [], []
    src, dst, km, minutes = [], [], [], []

    def index(n):
        i = ids.get(n.ref)
        if i is None:
            i = ids[n.ref] = len(lons)
            lons.append(n.lon)
            lats.append(n.lat)
        return i

    proc = osmium.FileProcessor(pbf).with_locations().with_filter(osmium.filter.KeyFilter("highway"))
    for obj in proc:
        if not obj.is_way():
            continue
        tags = obj.tags
        kind = tags.get("highway")
        if kind not in speeds or tags.get("access") in ("private", "no") or tags.get("motor_vehicle") == "no":
            continue
        speed = parse_speed(tags.get("maxspeed"), speeds[kind])
        oneway = tags.get("oneway")
        forward = oneway != "-1"
        backward = oneway not in ("yes", "true", "1") and not (
            oneway is None and (kind == "motorway" or tags.get("junction") == "roundabout"))
        if oneway == "-1":
            backward = True
        nodes = [n for n in obj.nodes if n.location.valid()
                 and lon_min <= n.lon <= lon_max and lat_min <= n.lat <= lat_max]
        for a, b in zip(nodes, nodes[1:]):
            d = float(haversine_km(a.lon, a.lat, b.lon, b.lat))
            i, j = index(a), index(b)
            if forward:
                src.append(i), dst.append(j), km.append(d), minutes.append(d / speed * 60)
            if backward:
                src.append(j), dst.append(i), km.append(d), minutes.append(d / speed * 60)

    n = len(lons)
    # keep the shortest of any parallel edges
    order = np.lexsort((km, dst, src))
    s, t = np.asarray(src)[order], np.asarray(dst)[order]
    first = np.ones(len(order), dtype=bool)
    first[1:] = (s[1:] != s[:-1]) | (t[1:] != t[:-1])
    s, t = s[first], t[first]
    d = np.maximum(np.asarray(km)[order][first], 1e-6)
    m = np.maximum(np.asarray(minutes)[order][first], 1e-6)
    dist = csr_matrix((d, (s, t)), shape=(n, n))
    time = csr_matrix((m, (s, t)), shape=(n, n))
    _, labels = connected_components(dist, connection="strong")
    keep = np.flatnonzero(labels == np.bincount(labels).argmax())
    return (np.asarray(lons)[keep], np.asarray(lats)[keep],
            dist[keep][:, keep].tocsr(), time[keep][:, keep].tocsr())


def paths_from(dist: csr_matrix, time: csr_matrix, source: int):
    """Distance-shortest paths from source: (km to every node, free-flow minutes along those paths)."""
    km, pred = dijkstra(dist, indices=source, return_predecessors=True)
    order = np.argsort(km, kind="stable")
    mins = np.full(len(km), math.inf)
    mins[source] = 0.0
    reached = order[(pred[order] >= 0) & np.isfinite(km[order])]
    edge = np.asarray(time[pred[reached], reached]).ravel()
    for node, minutes in zip(reached, edge):     # parents always precede children in km order
        mins[node] = mins[pred[node]] + minutes
    return km, mins
