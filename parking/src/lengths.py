"""Measure DDOT parking-inventory curb geometry, independently of space-count completeness."""

from pathlib import Path
from collections import defaultdict
import argparse, csv, gzip, hashlib, json, shutil
import numpy as np
import shapely
from shapely.geometry import shape, mapping
from pyproj import Transformer

GRID = 0.001  # computational topology grid (metres), not a source-accuracy claim
CATEGORIES = ("permit_zone", "paid_policy", "inventory_only", "needs_review")


def linear(g):
    if g.is_empty:
        return shapely.LineString()
    if g.geom_type in ("LineString", "MultiLineString"):
        return g
    if g.geom_type == "GeometryCollection":
        return shapely.union_all([linear(part) for part in g.geoms], grid_size=GRID)
    return shapely.LineString()


def union_length(geometries):
    return (
        float(shapely.union_all(geometries, grid_size=GRID).length)
        if geometries
        else 0.0
    )


def evidence(properties):
    policy = str(properties.get("PTP_POLICY_DESC") or "").strip()
    zone = str(properties.get("RPP_ZONE") or "").strip()
    if "lockout" in policy.lower():
        return "needs_review"
    if policy:
        return "paid_policy"
    if zone.upper() not in {"", "0", "NONE", "NULL", "N/A", "NA"}:
        return "permit_zone"
    return "inventory_only"


def build(parent, destination):
    parent = Path(parent)
    destination = Path(destination)
    if (
        parent.resolve() == destination.resolve()
        or parent.resolve() in destination.resolve().parents
    ):
        raise ValueError("Use a separate sibling directory for the derived release")
    if not (parent / "results/parking.json.gz").exists():
        from analyze import analyze

        analyze(parent)
    if not destination.exists():
        shutil.copytree(parent, destination)
    manifest = json.loads((parent / "manifest.json").read_text())
    for source in manifest["sources"]:
        p = parent / (source["layer"] + ".geojson")
        if hashlib.sha256(p.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError("Source hash mismatch")
    manifest["parent_snapshot_id"] = manifest["snapshot_id"]
    manifest["snapshot_id"] = destination.name
    manifest["calculation"] = "curb-length-v1"
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2))
    with gzip.open(parent / "results/parking.json.gz", "rt") as f:
        payload = json.load(f)
    fwd = Transformer.from_crs(4326, 26985, always_xy=True)
    inv = Transformer.from_crs(26985, 4326, always_xy=True)

    def project(g, t):
        return shapely.transform(
            shapely.force_2d(g),
            lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])),
        )

    clusters = sorted(payload["clusters"], key=lambda c: c["kpi"]["cluster_id"])
    zones = np.array(
        [project(shape(c["geometry"]), fwd) for c in clusters], dtype=object
    )
    # Use exact source cluster polygons, not the display simplifications.
    exact = json.loads((parent / "clusters.geojson").read_text())["features"]
    byid = {f["properties"]["GIS_ID"]: f for f in exact}
    zones = np.array(
        [
            shapely.set_precision(
                project(shape(byid[c["kpi"]["cluster_id"]]["geometry"]), fwd), GRID
            )
            for c in clusters
        ],
        dtype=object,
    )
    tree = shapely.STRtree(zones)
    for c in clusters:
        c["curbs"] = []
    pieces = defaultdict(lambda: defaultdict(list))
    all_lines = []
    outside = []
    ledger = []
    features = json.loads((parent / "curbs.geojson").read_text())["features"]
    for feature in features:
        p = feature["properties"]
        g = shapely.set_precision(project(shape(feature["geometry"]), fwd), GRID)
        if not g.is_valid:
            g = shapely.make_valid(g)
        all_lines.append(g)
        used = shapely.LineString()
        cat = evidence(p)
        # Stable cluster-ID precedence makes shared-boundary line ownership exclusive.
        for i in sorted(tree.query(g, predicate="intersects")):
            part = linear(
                shapely.difference(
                    linear(shapely.intersection(g, zones[i], grid_size=GRID)),
                    used,
                    grid_size=GRID,
                )
            )
            if part.length < 1e-7:
                continue
            lineparts = (
                [part]
                if part.geom_type in ("LineString", "MultiLineString")
                else [
                    x
                    for x in shapely.get_parts(part)
                    if x.geom_type in ("LineString", "MultiLineString")
                ]
            )
            part = shapely.union_all(lineparts)
            if not part.length:
                continue
            used = shapely.set_precision(
                shapely.union_all([used, part], grid_size=GRID), GRID
            )
            c = clusters[int(i)]
            key = c["kpi"]["cluster_id"]
            pieces[key][cat].append(part)
            row = dict(
                object_id=p["OBJECTID"],
                cluster_id=key,
                cluster=c["kpi"]["cluster"],
                address=p.get("BLOCK_ADDRESS_COMBINED") or "Unnamed curb",
                evidence=cat,
                length_m=part.length,
                source_record_length_m=g.length,
            )
            ledger.append(row)
            c["curbs"].append(
                dict(
                    object_id=p["OBJECTID"],
                    address=row["address"],
                    length_m=part.length,
                    source_length_m=g.length,
                    evidence=cat,
                    policy=p.get("PTP_POLICY_DESC") or "",
                    rpp_zone=p.get("RPP_ZONE") or "",
                    geometry=mapping(
                        project(
                            shapely.simplify(part, 0.2, preserve_topology=True), inv
                        )
                    ),
                )
            )
        rem = shapely.difference(g, used, grid_size=GRID)
        if rem.length > 1e-7:
            outside.append(rem)
            ledger.append(
                dict(
                    object_id=p["OBJECTID"],
                    cluster_id="unassigned",
                    cluster="Unassigned",
                    address=p.get("BLOCK_ADDRESS_COMBINED") or "",
                    evidence=cat,
                    length_m=rem.length,
                    source_record_length_m=g.length,
                )
            )
    rows = []
    city = defaultdict(float)
    for c in clusters:
        k = c["kpi"]
        groups = pieces[k["cluster_id"]]
        geoms = {
            cat: shapely.set_precision(
                shapely.union_all(groups[cat], grid_size=GRID), GRID
            )
            for cat in CATEGORIES
        }
        conflicts = []
        for a, cat in enumerate(CATEGORIES):
            for other in CATEGORIES[a + 1 :]:
                shared = linear(geoms[cat].intersection(geoms[other]))
                if shared.length > 1e-7:
                    conflicts.append(shared)
        conflict = shapely.set_precision(
            linear(shapely.union_all(conflicts, grid_size=GRID)), GRID
        )
        for cat in CATEGORIES:
            if cat != "needs_review":
                geoms[cat] = shapely.set_precision(
                    shapely.difference(geoms[cat], conflict, grid_size=GRID), GRID
                )
        geoms["needs_review"] = shapely.set_precision(
            shapely.union_all([geoms["needs_review"], conflict], grid_size=GRID), GRID
        )
        assigned = shapely.LineString()
        for cat in ["needs_review", "paid_policy", "permit_zone", "inventory_only"]:
            geoms[cat] = shapely.set_precision(
                shapely.difference(geoms[cat], assigned, grid_size=GRID), GRID
            )
            assigned = shapely.set_precision(
                shapely.union_all([assigned, geoms[cat]], grid_size=GRID), GRID
            )
        length = union_length([g for cat in CATEGORIES for g in groups[cat]])
        k["curb_length_m"] = length
        k["curb_length_per_1000"] = (
            1000 * length / k["residents_2020"] if k["residents_2020"] > 0 else None
        )
        for cat in CATEGORIES:
            k[cat + "_length_m"] = geoms[cat].length
            city[cat + "_length_m"] += geoms[cat].length
        k["category_residual_m"] = (
            sum(k[cat + "_length_m"] for cat in CATEGORIES) - length
        )
        city["category_residual_m"] += k["category_residual_m"]
        if abs(k["category_residual_m"]) > max(0.25, length * 1e-5):
            raise ValueError(
                "Evidence categories do not reconcile: "
                + str(
                    (
                        k["cluster"],
                        sum(k[cat + "_length_m"] for cat in CATEGORIES),
                        length,
                    )
                )
            )
        city["assigned_curb_length_m"] += length
        rows.append(
            {
                key: k[key]
                for key in [
                    "cluster_id",
                    "cluster",
                    "neighborhood_names",
                    "residents_2020",
                    "curb_length_m",
                    "curb_length_per_1000",
                    *[cat + "_length_m" for cat in CATEGORIES],
                ]
            }
        )
    total = union_length(all_lines)
    out = union_length(outside)
    if abs(city["assigned_curb_length_m"] + out - total) > 5.0:
        raise ValueError(
            "Curb length not conserved: "
            + str(
                (
                    city["assigned_curb_length_m"],
                    out,
                    total,
                    city["assigned_curb_length_m"] + out - total,
                )
            )
        )
    city["partition_residual_m"] = city["assigned_curb_length_m"] + out - total
    city["topology_grid_m"] = GRID
    city["curb_length_m"] = total
    city["outside_length_m"] = out
    city["source_record_length_m"] = sum(g.length for g in all_lines)
    city["duplicate_overlap_removed_m"] = city["source_record_length_m"] - total
    city["curb_length_per_1000"] = (
        1000 * total / payload["summary"]["totals"]["residents"]
    )
    payload["snapshot_id"] = destination.name
    payload["source_snapshot_id"] = manifest["parent_snapshot_id"]
    payload["schema_version"] = 2
    payload["clusters"] = clusters
    payload["summary"]["snapshot_id"] = destination.name
    payload["summary"]["lengths"] = dict(city)
    payload["summary"][
        "length_method"
    ] = "EPSG:26985; exact cluster clipping; shared-boundary ownership by stable GIS_ID; duplicate overlapping geometry unioned; no space conversion or usable-length deductions."
    results = destination / "results"
    results.mkdir(exist_ok=True)
    for name, records in [("curb_lengths", ledger), ("cluster_lengths", rows)]:
        with (results / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    (results / "verification.json").write_text(json.dumps(payload["summary"], indent=2))
    (results / "parking.json.gz").write_bytes(
        gzip.compress(
            json.dumps(payload, separators=(",", ":"), allow_nan=False).encode(),
            mtime=0,
        )
    )
    print(json.dumps(dict(city), indent=2))
    return payload


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("parent", type=Path)
    p.add_argument("destination", type=Path)
    a = p.parse_args()
    build(a.parent, a.destination)
