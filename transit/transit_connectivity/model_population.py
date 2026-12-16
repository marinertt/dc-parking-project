"""Allocate registered housing capacity to curbs and model household residents.

Requires Shapely 2.1+ and NumPy only when refreshing this cache.
Resident estimates combine current address-unit records with 2020–2024 ACS
household population per housing unit; they are not observed current counts.
"""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
import shapely
from shapely.geometry import shape, mapping
from build_heatmap import xy, R, COS

ROOT = Path(__file__).resolve().parent
SAME_STREET_LIMIT = 120.0
FALLBACK_LIMIT = 60.0


def number(value):
    try:
        value = float(value)
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def housing_units(properties):
    """Housing count includes single homes whose residential-unit-table count is 0."""
    main = number(properties.get("HOUSING_UNIT_COUNT"))
    if main is not None and main > 0:
        return main, "housing_count"
    fallback = number(properties.get("RESIDENTIAL_UNIT_COUNT"))
    if fallback is not None and fallback > 0:
        return fallback, "unit_table_fallback"
    return None, "missing_units"


def deduplicate(features):
    result = {}
    duplicates = 0
    excluded = 0
    for feature in features:
        p = feature["properties"]
        if p.get("ADDRESS_TYPE") != "ADDRESS":
            excluded += 1
            continue
        if p.get("MAR_ID") is None:
            excluded += 1
            continue
        key = str(int(p["MAR_ID"]))
        old = result.get(key)
        if old:
            duplicates += 1
            if (p.get("LAST_EDITED_DATE") or 0, p["OBJECTID"]) <= (
                old["properties"].get("LAST_EDITED_DATE") or 0,
                old["properties"]["OBJECTID"],
            ):
                continue
        result[key] = feature
    return (
        sorted(result.values(), key=lambda f: f["properties"]["MAR_ID"]),
        duplicates,
        excluded,
    )


def acs_rates(inputs):
    housing = {
        r["GEO_ID"]: r
        for r in json.loads((inputs / "acs2024_b25002_dc.json").read_text())
    }
    population = {
        r["GEO_ID"]: r
        for r in json.loads((inputs / "acs2024_b25008_dc.json").read_text())
    }
    result = {}
    for geoid, h in housing.items():
        pop = population.get(geoid, {})
        total = number(h.get("B25002_E001"))
        occupied = number(h.get("B25002_E002"))
        people = number(pop.get("B25008_E001"))
        # A formerly empty/suppressed area is not evidence that a current home
        # has zero residents. Use the broader supported geography instead.
        if (
            total is None
            or total <= 0
            or occupied is None
            or occupied <= 0
            or people is None
            or people <= 0
            or occupied > total
        ):
            continue
        result[geoid] = dict(
            people_per_unit=people / total,
            occupancy_rate=occupied / total,
            people_per_occupied_unit=people / occupied if occupied else None,
            acs_housing_units=total,
            acs_occupied_units=occupied,
            acs_household_population=people,
            housing_moe=number(h.get("B25002_M001")),
            occupied_moe=number(h.get("B25002_M002")),
            household_population_moe=number(pop.get("B25008_M001")),
        )
    return result


def select_rate(block_geoid, rates):
    for geoid, level in [
        ("1500000US" + block_geoid[:12], "block_group"),
        ("1400000US" + block_geoid[:11], "tract"),
        ("0500000US11001", "county"),
    ]:
        if geoid in rates:
            return {**rates[geoid], "geography": geoid, "level": level}
    return None


def project(geometries):
    return shapely.transform(
        np.asarray(geometries, dtype=object),
        lambda c: np.column_stack(
            (np.deg2rad(c[:, 0] + 77) * R * COS, np.deg2rad(c[:, 1] - 38.9) * R)
        ),
    )


def match_census(points, geometries):
    tree = shapely.STRtree(geometries)
    pi, bi = tree.query(points, predicate="intersects")
    result = np.full(len(points), -1, dtype=int)
    counts = np.bincount(pi, minlength=len(points))
    unique = counts[pi] == 1
    result[pi[unique]] = bi[unique]
    return result, int((counts > 1).sum())


def curb_components(faces):
    geometries = []
    face_indices = []
    routeids = []
    sides = []
    for i, face in enumerate(faces):
        for path in face["geometry"]["paths"]:
            if len(path) < 2:
                continue
            line = shapely.LineString([xy(*p) for p in path])
            if line.length <= 0.01:
                continue
            geometries.append(line)
            face_indices.append(i)
            routeids.append(str(face["attributes"].get("ROUTEID") or ""))
            sides.append(face["attributes"].get("SIDE"))
    return (
        np.array(geometries, dtype=object),
        np.array(face_indices),
        np.array(routeids),
        np.array(sides),
    )


def assign_faces(points, properties, address_blocks, block_geometries, components):
    """Assign an address once, to an outward-facing curb in its Census block."""
    geometries, face_indices, routeids, sides = components
    tree = shapely.STRtree(geometries)
    lengths = shapely.length(geometries)
    block_buffers = shapely.buffer(block_geometries, 0.5)
    result = np.full(len(points), -1, dtype=int)
    fallback = np.zeros(len(points), dtype=bool)
    gaps = np.full(len(points), np.nan)
    for start in range(0, len(points), 1000):
        end = min(start + 1000, len(points))
        coords = shapely.get_coordinates(points[start:end])
        boxes = shapely.box(
            coords[:, 0] - SAME_STREET_LIMIT,
            coords[:, 1] - SAME_STREET_LIMIT,
            coords[:, 0] + SAME_STREET_LIMIT,
            coords[:, 1] + SAME_STREET_LIMIT,
        )
        ai, ci = tree.query(boxes)
        ai = ai + start
        valid = address_blocks[ai] >= 0
        ai, ci = ai[valid], ci[valid]
        if not len(ai):
            continue
        distances = shapely.distance(points[ai], geometries[ci])
        address_routes = np.array([str(properties[i].get("ROUTEID") or "") for i in ai])
        same = (address_routes == routeids[ci]) & (address_routes != "")
        valid = distances <= np.where(same, SAME_STREET_LIMIT, FALLBACK_LIMIT)
        ai, ci, distances, same = (x[valid] for x in (ai, ci, distances, same))
        if not len(ai):
            continue
        position = shapely.line_locate_point(geometries[ci], points[ai])
        nearest = shapely.line_interpolate_point(geometries[ci], position)
        before = shapely.get_coordinates(
            shapely.line_interpolate_point(
                geometries[ci], np.maximum(position - 0.25, 0)
            )
        )
        after = shapely.get_coordinates(
            shapely.line_interpolate_point(
                geometries[ci], np.minimum(position + 0.25, lengths[ci])
            )
        )
        tangent = after - before
        normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
        normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
        normal[sides[ci] == "Right"] *= -1
        difference = shapely.get_coordinates(points[ai]) - shapely.get_coordinates(
            nearest
        )
        outward = (difference * normal).sum(axis=1) >= -1
        inside = shapely.covers(block_buffers[address_blocks[ai]], nearest)
        valid = outward & inside & np.isin(sides[ci], ["Left", "Right"])
        ai, ci, distances, same = (x[valid] for x in (ai, ci, distances, same))
        if not len(ai):
            continue
        order = np.lexsort((face_indices[ci], distances, ~same, ai))
        ordered = ai[order]
        first = np.r_[True, ordered[1:] != ordered[:-1]]
        chosen = order[first]
        result[ai[chosen]] = face_indices[ci[chosen]]
        fallback[ai[chosen]] = ~same[chosen]
        gaps[ai[chosen]] = distances[chosen]
        if start % 20000 == 0:
            print(f"Matched {end:,}/{len(points):,} housing addresses", flush=True)
    return result, fallback, gaps


def rate_flags(rate):
    flags = []
    if rate is None:
        return ["missing_demographic_rate"]
    if rate["level"] != "block_group":
        flags.append("broader_demographic_geography")
    if rate["acs_housing_units"] < 50:
        flags.append("small_acs_housing_sample")
    moe = rate["household_population_moe"]
    pop = rate["acs_household_population"]
    if moe is not None and pop > 0 and moe / pop > 0.3:
        flags.append("high_acs_sampling_uncertainty")
    if not rate["acs_occupied_units"]:
        flags.append("zero_acs_occupied_units")
    return flags


def aggregate(
    indices, properties, units, estimates, fallback, gaps, shared, context_block=None
):
    if not indices:
        return dict(
            estimate=None,
            housing_units=None,
            address_count=0,
            modeled_units=0,
            missing_unit_records=0,
            single_unit_addresses=0,
            multiunit_addresses=0,
            largest_address_units=None,
            rate_coverage_pct=None,
            context_block=context_block,
            flags=["no_matched_housing_records"],
        )
    known = [i for i in indices if units[i] is not None]
    modeled = [i for i in known if estimates[i] is not None]
    total_units = sum(units[i] for i in known)
    modeled_units = sum(units[i] for i in modeled)
    flags = []
    if len(known) < len(indices):
        flags.append("missing_recorded_units")
    if len(modeled) < len(known):
        flags.append("missing_demographic_rate")
    if any(fallback[i] for i in indices):
        flags.append("street_match_fallback")
    if any(math.isfinite(gaps[i]) and gaps[i] > 60 for i in indices):
        flags.append("long_building_to_curb_match")
    if any(shared[i] for i in indices):
        flags.append("shared_parcel_capacity_needs_review")
    return dict(
        estimate=round(sum(estimates[i] for i in modeled), 3) if modeled else None,
        housing_units=round(total_units, 3) if known else None,
        address_count=len(indices),
        modeled_units=round(modeled_units, 3),
        missing_unit_records=len(indices) - len(known),
        single_unit_addresses=sum(units[i] == 1 for i in known),
        multiunit_addresses=sum(units[i] > 1 for i in known),
        largest_address_units=max((units[i] for i in known), default=None),
        rate_coverage_pct=(
            round(100 * modeled_units / total_units, 1) if total_units else None
        ),
        context_block=context_block,
        flags=flags,
    )


def build(inputs, faces_path):
    started = time.time()
    faces = json.loads(faces_path.read_text())
    raw = json.loads((inputs / "housing_addresses.geojson").read_text())["features"]
    addresses, duplicates, excluded = deduplicate(raw)
    props = [f["properties"] for f in addresses]
    points = project([shape(f["geometry"]) for f in addresses])
    block_features = json.loads(
        (inputs / "census_blocks_population.geojson").read_text()
    )["features"]
    block_features = sorted(block_features, key=lambda f: f["properties"]["GEOCODE"])
    blocks = project([shapely.make_valid(shape(f["geometry"])) for f in block_features])
    rates = acs_rates(inputs)
    address_blocks, boundary_ambiguous = match_census(points, blocks)
    selected_rates = [
        select_rate(str(f["properties"]["GEOCODE"]), rates) for f in block_features
    ]
    unit_info = [housing_units(p) for p in props]
    units = [u for u, source in unit_info]
    estimates = [
        (
            units[i] * selected_rates[b]["people_per_unit"]
            if units[i] is not None and b >= 0 and selected_rates[b]
            else None
        )
        for i, b in enumerate(address_blocks)
    ]
    components = curb_components(faces)
    assigned, fallback, gaps = assign_faces(
        points, props, address_blocks, blocks, components
    )
    parcel_groups = defaultdict(list)
    for i, p in enumerate(props):
        if p.get("SSL") and units[i] is not None and units[i] > 1:
            parcel_groups[p["SSL"]].append(i)
    shared = np.zeros(len(props), dtype=bool)
    for members in parcel_groups.values():
        if len(members) > 1:
            shared[members] = True
    byface = defaultdict(list)
    byblock = defaultdict(list)
    for i, fi in enumerate(assigned):
        if fi >= 0:
            byface[int(fi)].append(i)
        if address_blocks[i] >= 0:
            byblock[int(address_blocks[i])].append(i)
    # Context for empty curbs is a single Census block on that curb's own side.
    context_points = []
    for face in faces:
        lines = [
            shapely.LineString([xy(*p) for p in path])
            for path in face["geometry"]["paths"]
            if len(path) > 1
        ]
        if not lines:
            context_points.append(shapely.Point())
            continue
        line = max(lines, key=lambda g: g.length)
        d = line.length / 2
        p = line.interpolate(d)
        a = line.interpolate(max(0, d - 0.25))
        b = line.interpolate(min(line.length, d + 0.25))
        dx, dy = b.x - a.x, b.y - a.y
        n = math.hypot(dx, dy) or 1
        sign = 1 if face["attributes"]["SIDE"] == "Left" else -1
        context_points.append(
            shapely.Point(p.x - sign * dy / n * 3, p.y + sign * dx / n * 3)
        )
    context, _ = match_census(np.array(context_points, dtype=object), blocks)
    face_results = {}
    for i, face in enumerate(faces):
        members = byface.get(i, [])
        if members:
            totals = defaultdict(float)
            for j in members:
                totals[int(address_blocks[j])] += units[j] or 0
            b = max(totals, key=totals.get)
        else:
            b = int(context[i])
        result = aggregate(
            members,
            props,
            units,
            estimates,
            fallback,
            gaps,
            shared,
            b if b >= 0 else None,
        )
        fflags = set(result["flags"])
        for j in members:
            fflags.update(rate_flags(selected_rates[int(address_blocks[j])]))
        result["flags"] = sorted(fflags)
        length = sum(
            shapely.LineString([xy(*p) for p in path]).length
            for path in face["geometry"]["paths"]
            if len(path) > 1
        )
        result["residents_per_100m"] = (
            round(result["estimate"] / length * 100, 3)
            if result["estimate"] is not None and length > 0
            else None
        )
        face_results[face["attributes"]["BLOCKFACEKEY"]] = result
    block_results = []
    for b, f in enumerate(block_features):
        p = f["properties"]
        members = byblock.get(b, [])
        result = aggregate(members, props, units, estimates, fallback, gaps, shared)
        flags = set(result["flags"]) | set(rate_flags(selected_rates[b]))
        if (p["P0050001"] or 0) > 0:
            flags.add("group_quarters_not_modeled")
        if any(assigned[j] < 0 for j in members):
            flags.add("some_housing_not_assigned_to_curbs")
        result.update(
            geoid=str(p["GEOCODE"]),
            population_2020=p["P0010001"],
            group_quarters_2020=p["P0050001"],
            housing_units_2020=p["H0010001"],
            occupied_units_2020=p["H0010002"],
            land_acres=(p["ALAND"] / 4046.8564224) if p.get("ALAND") else None,
            rate=selected_rates[b],
            flags=sorted(flags),
            geometry=mapping(
                shapely.simplify(shape(f["geometry"]), 0.00001, preserve_topology=True)
            ),
        )
        block_results.append(result)
    matched_units = sum(units[i] or 0 for i, fi in enumerate(assigned) if fi >= 0)
    assigned_residents = sum(
        estimates[i]
        for i, fi in enumerate(assigned)
        if fi >= 0 and estimates[i] is not None
    )
    # Conservation is evaluated before display rounding, at the input-record level.
    rounded_total = sum(r["estimate"] or 0 for r in face_results.values())
    if abs(rounded_total - assigned_residents) > 0.001 * len(faces):
        raise ValueError("Resident allocation does not conserve input estimates")
    source_metadata = json.loads((inputs / "population_sources.json").read_text())
    meta = dict(
        sources=source_metadata,
        blockfaces_sha256=hashlib.sha256(faces_path.read_bytes()).hexdigest(),
        method="registered housing units × local ACS household population / ACS total housing units; each MAR address assigned once to an outward-facing same-block curb",
        acs_period="2020–2024",
        housing_snapshot=source_metadata["downloaded_at"][:10],
        census_baseline_year=2020,
        same_street_match_limit_m=SAME_STREET_LIMIT,
        fallback_match_limit_m=FALLBACK_LIMIT,
        records=dict(
            source_addresses=len(raw),
            unique_housing_addresses=len(addresses),
            duplicate_mar_removed=duplicates,
            non_address_or_missing_mar_excluded=excluded,
            ambiguous_census_boundaries=boundary_ambiguous,
            unmatched_census_points=int((address_blocks < 0).sum()),
            assigned_to_faces=int((assigned >= 0).sum()),
            unmatched_to_faces=int((assigned < 0).sum()),
            recorded_units=sum(u or 0 for u in units),
            units_assigned_to_faces=matched_units,
            modeled_residents_assigned_to_faces=assigned_residents,
            model_faces=sum(r["estimate"] is not None for r in face_results.values()),
            model_blocks=sum(r["estimate"] is not None for r in block_results),
        ),
        caveat="Housing-based household-resident estimates mix current registered capacity with 2020–2024 average rates. Not observed current population, not capacity limits, and not group-quarters estimates. Shared physical buildings may have multiple address records; shared parcels are flagged.",
    )
    result = dict(meta=meta, features=face_results, blocks=block_results)
    (inputs / "blockface_population.json").write_text(
        json.dumps(result, separators=(",", ":"))
    )
    with (inputs / "population_address_audit.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "mar_id",
                "housing_units",
                "unit_source",
                "census_block",
                "blockface_id",
                "modeled_household_residents",
                "street_fallback",
                "curb_distance_m",
                "shared_parcel",
            ]
        )
        for i, p in enumerate(props):
            writer.writerow(
                [
                    int(p["MAR_ID"]),
                    units[i],
                    unit_info[i][1],
                    (
                        block_results[address_blocks[i]]["geoid"]
                        if address_blocks[i] >= 0
                        else ""
                    ),
                    (
                        faces[assigned[i]]["attributes"]["BLOCKFACEKEY"]
                        if assigned[i] >= 0
                        else ""
                    ),
                    estimates[i],
                    bool(fallback[i]),
                    round(gaps[i], 1) if math.isfinite(gaps[i]) else "",
                    bool(shared[i]),
                ]
            )
    print(json.dumps(meta, indent=2))
    print("Population modeling seconds:", round(time.time() - started, 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=ROOT / "inputs")
    parser.add_argument("--faces", type=Path)
    args = parser.parse_args()
    build(args.inputs, args.faces or args.inputs / "blockfaces.json")
