"""Build a compact rule-evidence map, respecting previously reviewed exclusions."""

from pathlib import Path
import argparse, gzip, json, hashlib, sys
import shapely, numpy as np
from shapely.geometry import shape, mapping
from pyproj import Transformer
from road_eligibility import is_highway, is_southwest_nonparking
from bridge_eligibility import whole_record_reason
from curb_parking_categories import map_category
from curb_rule_lengths import summarize
from neighborhood_rule_lengths import neighborhood_summaries
from geography_rule_lengths import build_geographies, attach_area_memberships


def export(project, destination):
    root = Path(project)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    data = root / "parking/data"
    source = data / "curb-parking-categories-v1/curb_parking_categories.geojson.gz"
    baseline = data / "20261214-bridge-exclusions"
    fwd = Transformer.from_crs(4326, 26985, always_xy=True)
    inv = Transformer.from_crs(26985, 4326, always_xy=True)

    def transform(g, t):
        return shapely.transform(
            shapely.force_2d(g),
            lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])),
        )

    def projected(g):
        return transform(shape(g), fwd)

    payload = json.load(gzip.open(baseline / "results/parking.json.gz", "rt"))
    raw = json.loads((baseline / "curbs.geojson").read_text())["features"]
    sites = payload["restricted_sites"]
    exclusion_lines = []
    mask = []
    excluded_ids = {
        c["object_id"]
        for cluster in payload["clusters"]
        for c in cluster["curbs"]
        if c["access_status"] != "candidate"
    }
    for site in sites:
        if site.get("geometry_kind") != "source_curbs":
            mask.append(projected(site["geometry"]))
    for f in raw:
        p = f["properties"]
        if (
            p["OBJECTID"] in excluded_ids
            or is_highway(p)
            or is_southwest_nonparking(p)
            or whole_record_reason(p)
        ):
            exclusion_lines.append(projected(f["geometry"]))
    # Offset lines from different inventories do not align exactly. Conservative
    # 8m display-only buffer; this is not a new curb-length/supply calculation.
    mask.append(shapely.union_all(exclusion_lines).buffer(8))
    bridges = json.loads(
        (data / "bridges-20261214/bridge-footprints.geojson").read_text()
    )
    mask.extend(projected(f["geometry"]).buffer(1) for f in bridges["features"])
    mask = shapely.union_all(mask)
    shapely.prepare(mask)
    zones = json.load(gzip.open(source, "rt"))["features"]
    records = []
    metric_records = []
    removed = 0
    clipped = 0
    for feature in zones:
        p = feature["properties"]
        g = projected(feature["geometry"])
        if not g.is_valid:
            g = shapely.make_valid(g)
        if g.intersects(mask):
            g = g.difference(mask)
            clipped += 1
            if g.is_empty:
                removed += 1
                continue
        if g.geom_type not in ["LineString", "MultiLineString"]:
            continue
        metric_records.append(
            {
                "key": (
                    p.get("blockface_key") or p["zone_id"],
                    p.get("route_id"),
                    p["side"],
                ),
                "category": map_category(p),
                "geometry": g,
            }
        )
        g = transform(g, inv)
        if g.geom_type not in ["LineString", "MultiLineString"]:
            continue
        coords = mapping(g)["coordinates"]

        def rounded(v):
            return (
                [round(x, 6) for x in v]
                if v and isinstance(v[0], (int, float))
                else [rounded(x) for x in v]
            )

        bands = p.get("schedule", {}).get("bands", [])
        schedule = "; ".join(
            " · ".join(
                str(v)
                for v in [
                    b.get("day_start"),
                    b.get("day_end"),
                    b.get("time_start_label"),
                    b.get("time_end_label"),
                ]
                if v
            )
            for b in bands
        )
        records.append(
            {
                "type": "Feature",
                "geometry": {"type": g.geom_type, "coordinates": rounded(coords)},
                "properties": {
                    "id": p["zone_id"],
                    "code": p["source_code"],
                    "category": p["parking_category"],
                    "display_category": map_category(p),
                    "timing": p["parking_timing"],
                    "side": p["side"],
                    "schedule": schedule or "Schedule unresolved",
                    "exception": p.get("source_exception"),
                    "reasons": p["parking_category_reasons"],
                },
            }
        )
    full_boundaries = {
        f["properties"]["GIS_ID"]: f["geometry"]
        for f in json.loads((baseline / "clusters.geojson").read_text())["features"]
    }
    neighborhood_inputs = [
        dict(c["kpi"], geometry=projected(full_boundaries[c["kpi"]["cluster_id"]]))
        for c in sorted(payload["clusters"], key=lambda c: c["kpi"]["cluster_id"])
    ]
    neighborhood_results, allocation = neighborhood_summaries(
        metric_records, neighborhood_inputs
    )
    original = {c["kpi"]["cluster_id"]: c for c in payload["clusters"]}
    neighborhood_features = [
        {
            "type": "Feature",
            "geometry": original[n["cluster_id"]]["geometry"],
            "properties": n,
        }
        for n in neighborhood_results
    ]
    additional_geographies, geography_audits, population_ledgers = build_geographies(
        data, metric_records, projected
    )
    all_geographies = dict(neighborhood=neighborhood_features, **additional_geographies)
    all_allocations = dict(neighborhood=allocation, **geography_audits)
    (data / "geographies-20261216/population-assignments.json").write_text(
        json.dumps(population_ledgers, separators=(",", ":"))
    )
    attach_area_memberships(records, all_geographies)
    from collections import Counter

    result = {
        "type": "FeatureCollection",
        "features": records,
        "neighborhoods": neighborhood_features,
        "geographies": all_geographies,
        "metadata": {
            "geography_allocations": all_allocations,
            "neighborhood_allocation": allocation,
            "combined_lengths": summarize(metric_records),
            "source_zones": len(zones),
            "displayed_zones": len(records),
            "fully_excluded": removed,
            "mask_intersections": clipped,
            "display_counts": dict(
                Counter(f["properties"]["display_category"] for f in records)
            ),
            "display_only_alignment_buffer_metres": 8,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "baseline_snapshot": "20261214-bridge-exclusions",
            "scope": "Posted-rule evidence, not current parking permission; known exclusion masks applied conservatively. Ratios unchanged.",
        },
    }
    (destination / "curb-rule-neighborhoods.json").write_text(
        json.dumps(
            {"allocation": allocation, "neighborhoods": neighborhood_results}, indent=2
        )
    )
    (destination / "curb-rule-geographies.json").write_text(
        json.dumps(
            {
                "allocations": all_allocations,
                "geographies": {
                    kind: [f["properties"] for f in rows]
                    for kind, rows in all_geographies.items()
                },
            },
            indent=2,
        )
    )
    raw = json.dumps(result, separators=(",", ":")).encode()
    target = destination / "curb-rule-map-data.json.gz"
    target.write_bytes(gzip.compress(raw, mtime=0))
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    versioned = "curb-rule-map-data-" + digest[:16] + ".json.gz"
    immutable = destination / versioned
    if immutable.exists() and immutable.read_bytes() != target.read_bytes():
        raise ValueError("Immutable map payload changed")
    immutable.write_bytes(target.read_bytes())
    (destination / "curb-rule-map-manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 4,
                "payload": versioned,
                "sha256": digest,
                "neighborhood_count": len(neighborhood_features),
                "geography_counts": {
                    kind: len(rows) for kind, rows in all_geographies.items()
                },
            },
            indent=2,
        )
    )
    (destination / "curb-rule-map-source.json").write_text(
        json.dumps(
            dict(
                result["metadata"],
                payload_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            ),
            indent=2,
        )
    )
    print(json.dumps(result["metadata"], indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("project")
    p.add_argument("destination")
    a = p.parse_args()
    export(a.project, a.destination)
