"""Build the DC blockface transit heatmap from cached public inputs.

Run with Python 3.10+: python build_heatmap.py --project /path/to/dc-parking-project
No third-party Python packages or API key are required for a cached build.
"""

import argparse
import base64
from collections import defaultdict
from datetime import datetime
import csv
import gzip
import hashlib
import heapq
import importlib.util
import json
import math
from pathlib import Path
import time
import zipfile
from transit_ratios import columns as ratio_columns

ROOT = Path(__file__).resolve().parent
R = 6371008.8
COS = math.cos(math.radians(38.9))
CELL = 60
MAX_WALK = 720  # 10 minutes at 1.2 metres/second
MAX_SNAP = 40
SCENARIOS = [
    ("weekday_am", "Wed Dec 9 · 7–9 am", "20261209", "07:00:00", "09:00:00"),
    ("weekday_midday", "Wed Dec 9 · noon–2 pm", "20261209", "12:00:00", "14:00:00"),
    ("weekday_evening", "Wed Dec 9 · 7–9 pm", "20261209", "19:00:00", "21:00:00"),
    ("saturday_midday", "Sat Dec 12 · noon–2 pm", "20261212", "12:00:00", "14:00:00"),
    ("saturday_evening", "Sat Dec 12 · 7–9 pm", "20261212", "19:00:00", "21:00:00"),
]


def xy(lon, lat):
    return math.radians(lon + 77) * R * COS, math.radians(lat - 38.9) * R


def cell(p):
    return math.floor(p[0] / CELL), math.floor(p[1] / CELL)


def mid_along(paths):
    segments = [
        (a, b, math.dist(a, b)) for path in paths for a, b in zip(path, path[1:])
    ]
    length = sum(d for a, b, d in segments)
    remaining = length / 2
    for a, b, d in segments:
        if d > 0 and remaining <= d:
            return (
                a[0] + (b[0] - a[0]) * remaining / d,
                a[1] + (b[1] - a[1]) * remaining / d,
            ), length
        remaining -= d
    return (paths[0][0], length) if paths and paths[0] else (None, 0)


def walk_graph(path):
    source = json.loads(path.read_text())
    nodes = {
        r["id"]: (xy(r["lon"], r["lat"]), r.get("tags", {}))
        for r in source["elements"]
        if r["type"] == "node"
    }
    graph = defaultdict(list)
    edges = []
    grid = defaultdict(list)
    excluded = {
        "motorway",
        "motorway_link",
        "trunk",
        "trunk_link",
        "construction",
        "proposed",
        "raceway",
        "bus_guideway",
        "busway",
        "platform",
        "corridor",
        "elevator",
    }
    allowed = {"yes", "designated", "permissive", "official"}
    for way in source["elements"]:
        if way["type"] != "way":
            continue
        tags = way.get("tags", {})
        foot = tags.get("foot", "")
        if (
            foot in {"no", "private", "use_sidepath"}
            or tags.get("area") == "yes"
            or tags.get("indoor") == "yes"
        ):
            continue
        if (
            tags.get("access") in {"no", "private", "customers", "delivery", "permit"}
            and foot not in allowed
        ):
            continue
        if tags.get("highway") in excluded and foot not in allowed:
            continue
        if tags.get("sidewalk") == "separate" and tags.get("highway") not in {
            "footway",
            "path",
        }:
            continue
        for a, b in zip(way["nodes"], way["nodes"][1:]):
            if a not in nodes or b not in nodes:
                continue
            if any(
                nodes[n][1].get("foot") in {"no", "private"}
                or (
                    nodes[n][1].get("access") in {"no", "private"}
                    and nodes[n][1].get("foot") not in allowed
                )
                for n in (a, b)
            ):
                continue
            p, q = nodes[a][0], nodes[b][0]
            length = math.dist(p, q)
            if length == 0:
                continue
            forward = tags.get("oneway:foot") != "-1"
            backward = tags.get("oneway:foot") != "yes"
            idx = len(edges)
            edges.append((a, b, p, q, length, forward, backward))
            # Reverse arcs support one bounded search per boarding location.
            if forward:
                graph[b].append((a, length))
            if backward:
                graph[a].append((b, length))
            x0, y0 = cell((min(p[0], q[0]), min(p[1], q[1])))
            x1, y1 = cell((max(p[0], q[0]), max(p[1], q[1])))
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    grid[x, y].append(idx)

    # Snap connectors are a local modelling approximation; keep them short.
    def snap(point):
        cx, cy = cell(point)
        candidates = set()
        for x in range(cx - 1, cx + 2):
            for y in range(cy - 1, cy + 2):
                candidates.update(grid.get((x, y), ()))
        best = None
        for idx in candidates:
            a, b, p, q, length, forward, backward = edges[idx]
            t = max(
                0,
                min(
                    1,
                    (
                        (point[0] - p[0]) * (q[0] - p[0])
                        + (point[1] - p[1]) * (q[1] - p[1])
                    )
                    / (length * length),
                ),
            )
            gap = math.dist(point, (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if gap <= MAX_SNAP and (best is None or gap < best[3]):
                best = (idx, t * length, (1 - t) * length, gap)
        return best

    return graph, edges, snap


def load_service(project):
    spec = importlib.util.spec_from_file_location(
        "dc_parking_transit", project / "dc_parking_transit.py"
    )
    gtfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gtfs)
    routes = []
    locations = []
    feed_meta = []
    for mode in ("bus", "rail"):
        path = project / "transit_data" / f"{mode}-gtfs-static.zip"
        with zipfile.ZipFile(path) as z:
            if any(gtfs.rows(z, "frequencies.txt")):
                raise ValueError("Expand frequencies.txt before analysis.")
            info = list(gtfs.rows(z, "feed_info.txt"))
            for _, _, date, _, _ in SCENARIOS:
                for r in info:
                    if (
                        r.get("feed_start_date", date) > date
                        or r.get("feed_end_date", date) < date
                    ):
                        raise ValueError(f"{mode} feed does not cover {date}")
            services = [gtfs.active_services(z, s[2]) for s in SCENARIOS]
            if any(not s for s in services):
                raise ValueError("Selected date has no scheduled service.")
            stops = {r["stop_id"]: r for r in gtfs.rows(z, "stops.txt")}
            route_rows = {r["route_id"]: r for r in gtfs.rows(z, "routes.txt")}
            trips = {r["trip_id"]: r for r in gtfs.rows(z, "trips.txt")}
            memberships = {
                tid: [i for i, s in enumerate(services) if trip["service_id"] in s]
                for tid, trip in trips.items()
            }
            relevant = {}
            for sid, r in stops.items():
                if not r.get("stop_lon") or not r.get("stop_lat"):
                    continue
                lon, lat = float(r["stop_lon"]), float(r["stop_lat"])
                if not (-77.135 <= lon <= -76.895 and 38.775 <= lat <= 39.010):
                    continue
                if mode == "bus":
                    relevant[sid] = sid
                elif r.get("location_type", "0") in ("0", ""):
                    relevant[sid] = r.get("parent_station") or sid
            counts = defaultdict(set)
            bounds = [(gtfs.seconds(s[3]), gtfs.seconds(s[4])) for s in SCENARIOS]
            for r in gtfs.rows(z, "stop_times.txt"):
                if r["stop_id"] not in relevant or r.get("pickup_type", "0") not in (
                    "",
                    "0",
                ):
                    continue
                tid = r["trip_id"]
                trip = trips.get(tid)
                if trip is None:
                    continue
                t = gtfs.seconds(r["departure_time"])
                if t is None:
                    continue
                for i in memberships[tid]:
                    lo, hi = bounds[i]
                    if lo <= t < hi:
                        counts[
                            (
                                relevant[r["stop_id"]],
                                trip["route_id"],
                                trip.get("direction_id", ""),
                                i,
                            )
                        ].add(tid)
            local_routes = sorted({rid for sid, rid, d, i in counts})
            route_index = {}
            for rid in local_routes:
                idx = len(routes)
                route_index[rid] = idx
                r = route_rows[rid]
                directions = sorted({d for sid, rr, d, i in counts if rr == rid})
                routes.append(
                    dict(
                        id=f"{mode}:{rid}",
                        name=r.get("route_short_name") or rid,
                        description=r["route_long_name"],
                        mode=mode,
                        directions=directions,
                    )
                )
            by_stop = defaultdict(list)
            keys = {(sid, rid, d) for sid, rid, d, i in counts}
            for sid, rid, d in sorted(keys):
                frequencies = [
                    len(counts.get((sid, rid, d, i), ()))
                    / ((bounds[i][1] - bounds[i][0]) / 3600)
                    for i in range(len(SCENARIOS))
                ]
                by_stop[sid].append([route_index[rid], d, frequencies])
            for sid, contributions in by_stop.items():
                stop = stops[sid]
                if mode == "bus":
                    points = [stop]
                else:
                    points = [
                        s
                        for s in stops.values()
                        if s.get("location_type") == "2"
                        and s.get("parent_station") == sid
                    ]
                    if not points:
                        continue  # Do not silently use an underground station centroid.
                for p in points:
                    locations.append(
                        dict(
                            id=f"{mode}:{p['stop_id']}",
                            name=p["stop_name"],
                            mode=mode,
                            station_id=sid if mode == "rail" else "",
                            lon=float(p["stop_lon"]),
                            lat=float(p["stop_lat"]),
                            service=contributions,
                        )
                    )
            feed_meta.append(
                dict(
                    mode=mode,
                    info=info,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                )
            )
    return routes, locations, feed_meta


def connections(graph, edges, snap, faces, locations):
    at_node = defaultdict(list)
    at_edge = defaultdict(list)
    status = []
    for i, f in enumerate(faces):
        paths = [[xy(*p) for p in path] for path in f["geometry"]["paths"]]
        midpoint, length = mid_along(paths)
        found = snap(midpoint) if midpoint else None
        status.append(found)
        if found:
            edge, da, db, gap = found
            a, b, p, q, length, forward, backward = edges[edge]
            if backward:
                at_node[a].append((i, da + gap))
            if forward:
                at_node[b].append((i, db + gap))
            at_edge[edge].append((i, da, gap))
    links = [[] for f in faces]
    unmatched = []
    for locid, loc in enumerate(locations):
        found = snap(xy(loc["lon"], loc["lat"]))
        if not found:
            unmatched.append(loc["id"])
            continue
        edge, da, db, gap = found
        a, b, p, q, length, forward, backward = edges[edge]
        # Reverse search: calculate paths FROM each face TO this boarding point.
        # Thus reverse graph arcs are needed, and face offsets are inverted too.
        queue = []
        if forward:
            queue.append((da + gap, a))
        if backward:
            queue.append((db + gap, b))
        distances = {}
        face_dist = {}
        while queue:
            distance, node = heapq.heappop(queue)
            if distance > MAX_WALK or node in distances:
                continue
            distances[node] = distance
            for fi, offset in at_node.get(node, ()):
                d = distance + offset
                if d <= MAX_WALK:
                    face_dist[fi] = min(d, face_dist.get(fi, float("inf")))
            for other, cost in graph.get(node, ()):
                if other not in distances and distance + cost <= MAX_WALK:
                    heapq.heappush(queue, (distance + cost, other))
        for fi, along, fgap in at_edge.get(edge, ()):
            if (along > da and not backward) or (along < da and not forward):
                continue
            distance = abs(along - da) + gap + fgap
            if distance <= MAX_WALK:
                face_dist[fi] = min(distance, face_dist.get(fi, float("inf")))
        for fi, distance in face_dist.items():
            links[fi].append([locid, round(distance, 1)])
        if locid % 300 == 0:
            print(f"Connected {locid}/{len(locations)} boarding locations", flush=True)
    return status, links, unmatched


def score(
    routes,
    locations,
    links,
    scenario,
    walk=MAX_WALK,
    weight=0.7,
    mode="all",
    full_precision=False,
):
    best = {}
    weights = {}
    raw = set()
    for locid, distance in links:
        if distance > walk:
            continue
        loc = locations[locid]
        if mode != "all" and loc["mode"] != mode:
            continue
        decay = math.exp(-distance / 360)
        for rid, direction, freqs in loc["service"]:
            frequency = freqs[scenario]
            if frequency <= 0:
                continue
            key = rid, direction
            raw.add(rid)
            best[key] = max(best.get(key, 0), frequency * decay)
            weights[key] = max(weights.get(key, 0), decay)
    f = sum(v / len(routes[rid]["directions"]) for (rid, d), v in best.items())
    r = sum(v / len(routes[rid]["directions"]) for (rid, d), v in weights.items())
    value = 100 * (weight * min(f / 20, 1) + (1 - weight) * min(r / 6, 1))
    return (
        (value, f, r, len(raw))
        if full_precision
        else (round(value, 2), round(f, 3), round(r, 3), len(raw))
    )


def match_road(attrs, candidates):
    """Join one curb segment to a roadway block on ROUTEID and linear overlap."""
    start, end = attrs.get("MEAS_FROM"), attrs.get("MEAS_TO")
    if not candidates or start is None or end is None:
        return {}
    lo, hi = sorted((float(start), float(end)))
    mid = (lo + hi) / 2

    def match_key(r):
        if r.get("FROMMEASURE") is None or r.get("TOMEASURE") is None:
            return (-1, float("-inf"))
        a, b = sorted((float(r["FROMMEASURE"]), float(r["TOMEASURE"])))
        return (max(0, min(hi, b) - max(lo, a)), -abs(mid - (a + b) / 2))

    road = max(candidates, key=match_key)
    return road if match_key(road)[0] > 0 else {}


def attach_landuse(payload, inputs):
    path = inputs / "blockface_landuse.json"
    if not path.is_file():
        raise ValueError(
            "Land-use classifications missing: run download_landuse.py and classify_landuse.py first."
        )
    cache = json.loads(path.read_text())
    expected = payload["meta"]["source_manifest"]["blockfaces.json"]["sha256"]
    if cache["meta"]["blockfaces_sha256"] != expected:
        raise ValueError(
            "Land-use classifications use different blockfaces; rerun classify_landuse.py."
        )
    faces_path = inputs / "blockfaces.json"
    if (
        faces_path.is_file()
        and hashlib.sha256(faces_path.read_bytes()).hexdigest() != expected
    ):
        raise ValueError(
            "Blockface input differs from its manifest; refresh classification and input provenance."
        )
    parcel_path = inputs / "landuse.geojson"
    if (
        parcel_path.is_file()
        and hashlib.sha256(parcel_path.read_bytes()).hexdigest()
        != cache["meta"]["source"]["sha256"]
    ):
        raise ValueError("Parcel input changed; rerun classify_landuse.py.")
    if set(cache["features"]) != {f["id"] for f in payload["features"]}:
        raise ValueError(
            "Land-use classifications do not cover the same blockface IDs."
        )
    for f in payload["features"]:
        f["land_use"] = cache["features"][f["id"]]
    payload["meta"]["land_use"] = cache["meta"]
    payload["meta"]["land_use"]["classification_sha256"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def attach_population(payload, inputs):
    path = inputs / "blockface_population.json"
    if not path.is_file():
        raise ValueError(
            "Population cache missing: run download_population.py and model_population.py."
        )
    cache = json.loads(path.read_text())
    expected = payload["meta"]["source_manifest"]["blockfaces.json"]["sha256"]
    if cache["meta"]["blockfaces_sha256"] != expected:
        raise ValueError(
            "Population estimates use different blockfaces; rerun model_population.py."
        )
    if set(cache["features"]) != {f["id"] for f in payload["features"]}:
        raise ValueError("Population estimates do not cover the same blockface IDs.")
    for name in ["housing_addresses.geojson", "census_blocks_population.geojson"]:
        source_path = inputs / name
        if (
            source_path.exists()
            and hashlib.sha256(source_path.read_bytes()).hexdigest()
            != cache["meta"]["sources"]["sources"][name]["sha256"]
        ):
            raise ValueError(
                "Population input changed; rerun model_population.py: " + name
            )
    for table in ["b25002", "b25008"]:
        path_subset = inputs / f"acs2024_{table}_dc.json"
        if (
            path_subset.exists()
            and hashlib.sha256(path_subset.read_bytes()).hexdigest()
            != cache["meta"]["sources"]["sources"]["acs_" + table]["subset_sha256"]
        ):
            raise ValueError("ACS population input changed; rerun model_population.py.")
    for f in payload["features"]:
        f["population"] = cache["features"][f["id"]]
    payload["population_blocks"] = cache["blocks"]
    payload["meta"]["population"] = cache["meta"]
    payload["meta"]["population"]["cache_sha256"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def population_csv_values(payload, feature):
    pop = feature["population"]
    b = pop["context_block"]
    context = payload["population_blocks"][b] if b is not None else None
    return [
        pop["estimate"],
        pop["housing_units"],
        pop["address_count"],
        pop["modeled_units"],
        pop["missing_unit_records"],
        pop["single_unit_addresses"],
        pop["multiunit_addresses"],
        pop["largest_address_units"],
        pop["residents_per_100m"],
        context["geoid"] if context else "",
        context["population_2020"] if context else "",
        context["estimate"] if context else "",
        context["housing_units"] if context else "",
        "; ".join(pop["flags"]),
    ]


def write_outputs(payload, output):
    output.mkdir(parents=True, exist_ok=True)
    features, routes, locations, metadata = (
        payload[k] for k in ("features", "routes", "locations", "meta")
    )
    land_columns = [
        "land_use",
        "land_use_confidence",
        "known_frontage_pct",
        "residential_frontage_pct",
        "commercial_frontage_pct",
        "mixed_frontage_pct",
        "other_frontage_pct",
        "unknown_frontage_pct",
        "land_use_flags",
    ]
    population_columns = [
        "modeled_household_residents",
        "recorded_housing_units",
        "housing_address_records",
        "modeled_housing_units",
        "missing_unit_records",
        "single_unit_addresses",
        "multiunit_addresses",
        "largest_address_units",
        "modeled_residents_per_100m",
        "context_census_block",
        "context_census_population_2020",
        "context_whole_block_modeled_residents",
        "context_whole_block_recorded_units",
        "population_flags",
    ]
    ratio_names = list(ratio_columns(None, None, None))
    metadata["ratios"] = dict(
        numerator="Full adjacent Census-block residents repeated per connected blockface, not allocated face residents",
        modeled_basis="Modeled household residents from housing/ACS model",
        census2020_basis="2020 Census total population, including group quarters",
        denominators=[
            "distance-weighted directional-average departures per hour",
            "0–100 transit access score",
        ],
        zero_denominator="no_service for positive population; not_applicable for zero population; numeric value left empty",
        missing_data="unknown; not converted to zero",
        aggregation="Repeated resident numerators are not additive across blockfaces",
    )
    for scenario, info in enumerate(metadata["scenarios"]):
        with (output / f"blockface_scores_{info['id']}.csv").open(
            "w", newline=""
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(
                [
                    "blockface_id",
                    "name",
                    "side",
                    "ward",
                    "status",
                    "score_0_100",
                    "weighted_departures_per_hour",
                    "effective_routes",
                    "distinct_routes",
                    "snap_m",
                    *land_columns,
                    *population_columns,
                    *ratio_names,
                ]
            )
            for f in features:
                values = (
                    score(routes, locations, f["links"], scenario)
                    if f["matched"]
                    else ("", "", "", "")
                )
                lu = f["land_use"]
                raw_score, raw_frequency, _, _ = (
                    score(routes, locations, f["links"], scenario, full_precision=True)
                    if f["matched"]
                    else (None, None, None, None)
                )
                block_index = f["population"]["context_block"]
                block = (
                    payload["population_blocks"][block_index]
                    if block_index is not None
                    else None
                )
                ratios = ratio_columns(block, raw_frequency, raw_score, f["matched"])
                writer.writerow(
                    [
                        f["id"],
                        f["name"],
                        f["side"],
                        f["ward"],
                        "modeled" if f["matched"] else "unmatched",
                        *values,
                        f["snap_m"],
                        lu["category"],
                        lu["confidence"],
                        lu["coverage_pct"],
                        *[
                            lu["frontage_pct"][c]
                            for c in [
                                "residential",
                                "commercial",
                                "mixed",
                                "other",
                                "unknown",
                            ]
                        ],
                        "; ".join(lu["flags"]),
                        *population_csv_values(payload, f),
                        *[ratios[name] for name in ratio_names],
                    ]
                )
    with (output / "census_block_population.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "census_block",
                "modeled_household_residents",
                "recorded_housing_units",
                "housing_address_records",
                "missing_unit_records",
                "census_population_2020",
                "census_group_quarters_2020",
                "census_housing_units_2020",
                "acs_rate_geography",
                "acs_occupancy_rate",
                "acs_people_per_occupied_unit",
                "flags",
            ]
        )
        for b in payload["population_blocks"]:
            rate = b["rate"] or {}
            writer.writerow(
                [
                    b["geoid"],
                    b["estimate"],
                    b["housing_units"],
                    b["address_count"],
                    b["missing_unit_records"],
                    b["population_2020"],
                    b["group_quarters_2020"],
                    b["housing_units_2020"],
                    rate.get("geography"),
                    rate.get("occupancy_rate"),
                    rate.get("people_per_occupied_unit"),
                    "; ".join(b["flags"]),
                ]
            )
    (output / "manifest.json").write_text(json.dumps(metadata, indent=2))
    encoded = base64.b64encode(
        gzip.compress(json.dumps(payload, separators=(",", ":")).encode())
    ).decode()
    template = (ROOT / "heatmap_template.html").read_text()
    page = (
        template.replace("__LEAFLET_CSS__", (ROOT / "assets/leaflet.css").read_text())
        .replace("__LEAFLET_JS__", (ROOT / "assets/leaflet.js").read_text())
        .replace("__PAYLOAD__", encoded)
        .replace("__WATER_GEOMETRY__", (ROOT / "assets/water.geojson").read_text())
    )
    (output / "dc_transit_heatmap.html").write_text(page)
    (output / "heatmap_data.json.gz").write_bytes(
        gzip.compress(json.dumps(payload, separators=(",", ":")).encode())
    )
    return page


def build(project):
    started = time.time()
    inputs = ROOT / "inputs"
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    faces = json.loads((inputs / "blockfaces.json").read_text())
    names = defaultdict(list)
    for r in json.loads((inputs / "street_names.json").read_text()):
        names[str(r["ROUTEID"])].append(r)
    routes, locations, feed_meta = load_service(project)
    print(
        f"{len(faces)} blockfaces, {len(routes)} routes, {len(locations)} stops/entrances",
        flush=True,
    )
    graph, edges, snap = walk_graph(inputs / "osm_walk.json")
    print(f"{len(graph)} walking nodes, {len(edges)} edges", flush=True)
    status, links, unmatched = connections(graph, edges, snap, faces, locations)
    features = []
    for i, f in enumerate(faces):
        attrs = f["attributes"]
        candidates = names.get(str(attrs["ROUTEID"]), [])
        # ROUTEID spans a whole street: use linear measures to select its block.
        # Assigning a single name per ROUTEID would repeat the wrong address range.
        road = match_road(attrs, candidates)
        name = (
            road.get("BLOCK_NAME")
            or " ".join(
                str(road.get(x) or "") for x in ["STREETNAME", "STREETTYPE"]
            ).strip()
            or "Unnamed segment"
        )
        features.append(
            dict(
                id=attrs["BLOCKFACEKEY"],
                name=name,
                side=attrs["SIDE"],
                ward=road.get("WARD_ID"),
                roadtype=road.get("ROADTYPE"),
                matched=status[i] is not None,
                snap_m=round(status[i][3], 1) if status[i] else None,
                paths=[
                    [[round(p[0], 6), round(p[1], 6)] for p in path]
                    for path in f["geometry"]["paths"]
                ],
                links=links[i],
            )
        )
    source_manifest = json.loads((inputs / "manifest.json").read_text())
    source_manifest["street_names.json"] = {
        "sha256": hashlib.sha256(
            (inputs / "street_names.json").read_bytes()
        ).hexdigest(),
        "source": "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/163",
    }
    metadata = dict(
        scenarios=[
            dict(id=s[0], label=s[1], date=s[2], start=s[3], end=s[4])
            for s in SCENARIOS
        ],
        feeds=feed_meta,
        source_manifest=source_manifest,
        walking_nodes=len(graph),
        walking_edges=len(edges),
        blockfaces=len(faces),
        matched_blockfaces=sum(s is not None for s in status),
        unmatched_boarding_locations=unmatched,
        defaults=dict(
            frequency_weight=0.7,
            route_weight=0.3,
            frequency_reference=20,
            route_reference=6,
            max_walk_metres=MAX_WALK,
            walk_speed_mps=1.2,
            decay_metres=360,
            max_snap_metres=MAX_SNAP,
        ),
        scope="WMATA bus and rail only; modeled OSM walking distance from blockface midpoint to stop or rail entrance.",
    )
    payload = dict(features=features, routes=routes, locations=locations, meta=metadata)
    attach_landuse(payload, inputs)
    attach_population(payload, inputs)
    page = write_outputs(payload, output)
    print(
        json.dumps(
            {
                k: metadata[k]
                for k in [
                    "blockfaces",
                    "matched_blockfaces",
                    "walking_nodes",
                    "walking_edges",
                ]
            },
            indent=2,
        )
    )
    print(
        f"Unmatched boarding locations: {len(unmatched)}; build seconds: {time.time()-started:.1f}; HTML bytes: {len(page):,}",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument(
        "--weekday", default="20261209", help="Weekday service date YYYYMMDD"
    )
    parser.add_argument(
        "--saturday", default="20261212", help="Saturday service date YYYYMMDD"
    )
    args = parser.parse_args()
    weekday = datetime.strptime(args.weekday, "%Y%m%d")
    saturday = datetime.strptime(args.saturday, "%Y%m%d")
    if weekday.weekday() > 4 or saturday.weekday() != 5:
        parser.error("Choose a Monday–Friday date and a Saturday date.")
    for i, (sid, label, date, start, end) in enumerate(SCENARIOS):
        chosen = weekday if i < 3 else saturday
        label = chosen.strftime("%a %b %d") + " · " + label.split(" · ", 1)[1]
        SCENARIOS[i] = (sid, label, chosen.strftime("%Y%m%d"), start, end)
    build(args.project)
