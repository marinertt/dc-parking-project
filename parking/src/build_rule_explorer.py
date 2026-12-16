"""Build the audited curb-rule explorer with arbitrary selections and removals."""

from pathlib import Path
from collections import Counter
import argparse, gzip, json, hashlib, math
import numpy as np, shapely
from shapely.geometry import shape, mapping
from pyproj import Transformer
from road_eligibility import is_highway, is_southwest_nonparking
from bridge_eligibility import whole_record_reason
from curb_parking_categories import map_category
from rule_sections import make_sections, BITS, DEFAULT_MASK, BLOCKED_MASK, selected

PALETTE = {
    "permitted_with_conditions": (
        "Permitted with conditions",
        "#23816d",
        "Payment, time limits or permit conditions apply.",
    ),
    "scheduled_restriction": (
        "Scheduled / rush-hour restrictions",
        "#d99300",
        "Parking is restricted on specified days or hours; this is not an all-week ban.",
    ),
    "event_restriction": (
        "Sweeping / snow / event restrictions",
        "#dc6526",
        "Restrictions depend on the posted schedule or event.",
    ),
    "unknown": (
        "Unknown / unresolved",
        "#85858c",
        "The data does not establish the parking rule. Unknown does not mean permitted.",
    ),
    "prohibited": (
        "All-week prohibition",
        "#bd283b",
        "The native record says no parking all week; exceptions and source errors may remain.",
    ),
    "reserved_special_use": (
        "Reserved / special use",
        "#7053a1",
        "Accessible, bus, loading, official, residents-only or other designated use.",
    ),
}


def build(root, destination):
    root = Path(root)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    data = root / "parking/data"
    legacy = root / "parking/web"
    baseline = data / "20261214-bridge-exclusions"
    old_manifest = json.loads((legacy / "curb-rule-map-manifest.json").read_text())
    old_bytes = (legacy / old_manifest["payload"]).read_bytes()
    if hashlib.sha256(old_bytes).hexdigest() != old_manifest["sha256"]:
        raise ValueError("Pinned geography payload hash mismatch")
    old = json.loads(gzip.decompress(old_bytes))
    geographies = old["geographies"]
    for features in geographies.values():
        for f in features:
            f["properties"] = {
                k: v
                for k, v in f["properties"].items()
                if k
                in [
                    "cluster_id",
                    "cluster",
                    "neighborhood_names",
                    "residents_2020",
                    "parent_anc",
                    "population_basis",
                    "boundary_vintage",
                ]
            }
    categories_source = (
        data / "curb-parking-categories-v1/curb_parking_categories.geojson.gz"
    )
    if (
        hashlib.sha256(categories_source.read_bytes()).hexdigest()
        != old["metadata"]["source_sha256"]
    ):
        raise ValueError("Classified zone input hash mismatch")
    forward = Transformer.from_crs(4326, 26985, always_xy=True)
    inverse = Transformer.from_crs(26985, 4326, always_xy=True)

    def transform(g, t):
        return shapely.transform(
            shapely.force_2d(g),
            lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])),
        )

    def projected(g):
        g = transform(shape(g), forward)
        return shapely.make_valid(g) if not g.is_valid else g

    baseline_payload = json.load(gzip.open(baseline / "results/parking.json.gz", "rt"))
    raw_curbs = json.loads((baseline / "curbs.geojson").read_text())["features"]
    lines = []
    masks = []
    excluded_ids = {
        c["object_id"]
        for area in baseline_payload["clusters"]
        for c in area["curbs"]
        if c["access_status"] != "candidate"
    }
    for site in baseline_payload["restricted_sites"]:
        if site.get("geometry_kind") != "source_curbs":
            masks.append(projected(site["geometry"]))
    for f in raw_curbs:
        p = f["properties"]
        if (
            p["OBJECTID"] in excluded_ids
            or is_highway(p)
            or is_southwest_nonparking(p)
            or whole_record_reason(p)
        ):
            lines.append(projected(f["geometry"]))
    masks.append(shapely.union_all(lines).buffer(8))
    bridges = json.loads(
        (data / "bridges-20261214/bridge-footprints.geojson").read_text()
    )["features"]
    masks.extend(projected(f["geometry"]).buffer(1) for f in bridges)
    mask = shapely.union_all(masks)
    shapely.prepare(mask)
    raw_zones = json.load(gzip.open(categories_source, "rt"))["features"]
    zones = []
    public_zones = []
    for f in raw_zones:
        p = f["properties"]
        zones.append(
            dict(
                zone_id=p["zone_id"],
                measure_from=p["measure_from"],
                measure_to=p["measure_to"],
                key=(p.get("blockface_key") or p["zone_id"], p["route_id"], p["side"]),
                category=map_category(p),
                geometry=projected(f["geometry"]),
            )
        )
        public_zones.append(
            {
                k: p.get(k)
                for k in [
                    "zone_id",
                    "source_code",
                    "side",
                    "schedule",
                    "source_exception",
                    "review_flags",
                    "parking_timing",
                ]
            }
        )
    sections, stats, invalid, ratios = make_sections(zones, mask)
    print("Route sections", stats, flush=True)
    full_clusters = {
        f["properties"]["GIS_ID"]: f["geometry"]
        for f in json.loads((baseline / "clusters.geojson").read_text())["features"]
    }
    area_trees = {}
    area_polygons = {}
    for kind, features in geographies.items():
        geoms = [
            projected(
                full_clusters[f["properties"]["cluster_id"]]
                if kind == "neighborhood"
                else f["geometry"]
            )
            for f in features
        ]
        area_polygons[kind] = geoms
        area_trees[kind] = shapely.STRtree(geoms)
    encoded = []
    totals_by_kind = {k: [0.0 for _ in v] for k, v in geographies.items()}
    unassigned = Counter()
    all_selected = 0.0
    all_net = 0.0
    mask_lengths = Counter()
    lengths = []
    for i, s in enumerate(sections):
        line = s["geometry"]
        length = line.length
        allocations = {}
        for kind, tree in area_trees.items():
            remaining = line
            assigned = []
            for index in sorted(tree.query(line, predicate="intersects")):
                index = int(index)
                part = remaining.intersection(area_polygons[kind][index])
                m = part.length
                if m > 1e-8:
                    assigned.append([index, m])
                remaining = remaining.difference(area_polygons[kind][index])
            residual = length - sum(m for _, m in assigned)
            if residual < -1e-5:
                raise ValueError("Area allocation overlaps")
            allocations[kind] = assigned
            if selected(s["mask"]):
                unassigned[kind] += max(0, residual)
                for index, m in assigned:
                    totals_by_kind[kind][index] += m
        if selected(s["mask"]):
            all_selected += length
        if selected(s["mask"], exclude_blocked=True):
            all_net += length
        mask_lengths[s["mask"]] += length
        lengths.append(length)
        xy = np.asarray(line.coords)
        lon, lat = inverse.transform(xy[:, 0], xy[:, 1])
        coords = np.column_stack([lon, lat]).round(7).tolist()
        encoded.append(
            [s["id"], length, s["mask"], coords, allocations, s["zone_indices"]]
        )
        if i % 50000 == 0:
            print("Allocated sections", i, "/", len(sections), flush=True)
    allocations_audit = {}
    for kind, values in totals_by_kind.items():
        residual = sum(values) + unassigned[kind] - all_selected
        if abs(residual) > 0.01:
            raise ValueError("Length conservation failure " + kind)
        allocations_audit[kind] = dict(
            assigned_m=sum(values),
            unassigned_m=unassigned[kind],
            residual_m=residual,
            population_2020=sum(
                f["properties"]["residents_2020"] for f in geographies[kind]
            ),
        )
    previous = old["metadata"]["combined_lengths"]["combined_unique_length_m"]
    audit = dict(
        version="rule-explorer-v1",
        stats=stats,
        default_selected_length_m=all_selected,
        default_without_blocked_m=all_net,
        previous_geometry_union_length_m=previous,
        change_from_previous_m=all_selected - previous,
        all_category_length_m=sum(mask_lengths.values()),
        category_mask_lengths_m=dict(mask_lengths),
        section_length_quantiles_m=np.quantile(
            lengths, [0, 0.25, 0.5, 0.75, 0.95, 1]
        ).tolist(),
        reference_geometry_to_route_measure_ratio_quantiles=np.quantile(
            ratios, [0, 0.01, 0.5, 0.99, 1]
        ).tolist(),
        allocations=allocations_audit,
        invalid_zones=invalid,
        source_sha256=hashlib.sha256(categories_source.read_bytes()).hexdigest(),
        pinned_geography_payload_sha256=old_manifest["sha256"],
        baseline_snapshot="20261214-bridge-exclusions",
        section_method="Split native route measures within each block-face/route/side, choose the shortest covering source zone for proportional geometry placement, apply reviewed exclusions, then split at 25 metres. Category masks retain all covering rules. Route measures place sections; EPSG:26985 geometry supplies metre lengths.",
        limitations=[
            "Native offset/reference geometry is modeled curb evidence, not surveyed usable capacity.",
            "Proportional placement along a source zone assumes route measures progress uniformly along its geometry; curvature and calibration can affect placement.",
            "Missing/equal route measures or zero geometry are listed and excluded from the section model.",
            "Unknown and timed rules do not establish current parking permission.",
            "Ward/ANC residents remain block-allocated; SMD residents use the published Office of Planning table.",
        ],
    )
    payload = dict(
        schema_version=5,
        visualization={
            "rate_bins": [0, 500, 1500, 3000, 5000, 8000, 12000, 20000],
            "rate_colors": [
                "#b2182b",
                "#d6604d",
                "#f4a582",
                "#fddbc7",
                "#d1cfe2",
                "#a3a4c5",
                "#767fa7",
                "#58648e",
            ],
            "overlap_color": "#b2188b",
            "removed_color": "#202735",
        },
        section_columns=[
            "id",
            "length_m",
            "category_mask",
            "coordinates",
            "area_allocations",
            "zone_indices",
        ],
        sections=encoded,
        zones=public_zones,
        geographies=geographies,
        categories=[
            dict(id=k, bit=BITS[k], label=v[0], color=v[1], definition=v[2])
            for k, v in PALETTE.items()
        ],
        metadata=audit,
        source_metadata=old["metadata"],
    )
    content = gzip.compress(
        json.dumps(payload, separators=(",", ":"), allow_nan=False).encode(), mtime=0
    )
    digest = hashlib.sha256(content).hexdigest()
    filename = "curb-rule-explorer-" + digest[:16] + ".json.gz"
    (destination / filename).write_bytes(content)
    (destination / "curb-rule-explorer-manifest.json").write_text(
        json.dumps(
            dict(
                schema_version=5,
                payload=filename,
                sha256=digest,
                section_count=len(sections),
                geography_counts={k: len(v) for k, v in geographies.items()},
            ),
            indent=2,
        )
    )
    (destination / "curb-rule-explorer-audit.json").write_text(
        json.dumps(audit, indent=2)
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in audit.items()
                if k not in ["invalid_zones", "category_mask_lengths_m"]
            },
            indent=2,
        ),
        flush=True,
    )
    return payload, audit


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("project")
    p.add_argument("destination")
    a = p.parse_args()
    build(a.project, a.destination)
