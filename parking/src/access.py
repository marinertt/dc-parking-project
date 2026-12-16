"""Separate restricted, unresolved, and outside-reviewed-site curb geometry."""

from pathlib import Path
from collections import defaultdict
import argparse, csv, gzip, hashlib, json, shutil
import numpy as np
import shapely
from shapely.geometry import shape, mapping
from pyproj import Transformer
from road_eligibility import (
    is_highway,
    is_wharf_nonparking,
    is_wharf_facing_maine,
    is_southwest_nonparking,
    southwest_exclusion_reason,
)
from bridge_eligibility import BridgeExclusions
from lengths import GRID, CATEGORIES, linear, union_length, evidence

STATUSES = ("candidate", "restricted", "access_review")


def union(items):
    return shapely.set_precision(linear(shapely.union_all(items, grid_size=GRID)), GRID)


def split_access(line, restricted, review):
    r = linear(shapely.intersection(line, restricted, grid_size=GRID))
    a = linear(
        shapely.difference(
            shapely.intersection(line, review, grid_size=GRID), r, grid_size=GRID
        )
    )
    c = linear(
        shapely.difference(
            line, shapely.union_all([r, a], grid_size=GRID), grid_size=GRID
        )
    )
    return {"candidate": c, "restricted": r, "access_review": a}


def build(
    parent,
    destination,
    boundaries,
    registry,
    metadata,
    provenance,
    section_writer=None,
    exclude_highways=False,
    exclude_wharf=False,
    southwest_frontage=False,
    bridge_data=None,
):
    parent = Path(parent)
    destination = Path(destination)
    if bridge_data and (not exclude_highways or not southwest_frontage):
        raise ValueError(
            "Bridge builds require current highway and Southwest exclusions"
        )
    bridge_policy = BridgeExclusions(bridge_data) if bridge_data else None
    if (
        parent.resolve() == destination.resolve()
        or parent.resolve() in destination.resolve().parents
    ):
        raise ValueError("Use a separate sibling release directory")
    provenance_data = json.loads(Path(provenance).read_text())
    if (
        hashlib.sha256(Path(boundaries).read_bytes()).hexdigest()
        != provenance_data["sha256"]
    ):
        raise ValueError("Boundary provenance hash mismatch")
    registry_data = json.loads(Path(registry).read_text())
    boundary_ids = [
        f["properties"]["GIS_ID"]
        for f in json.loads(Path(boundaries).read_text())["features"]
    ]
    site_ids = [s["site_id"] for s in registry_data["sites"]]
    if len(set(site_ids)) != len(site_ids) or set(boundary_ids) != set(site_ids):
        raise ValueError("Boundary/registry IDs differ")
    if any(
        s["status"] not in ("restricted", "access_review")
        for s in registry_data["sites"]
    ):
        raise ValueError("Unknown access status")
    if registry_data["boundary_review_metres"] < 0:
        raise ValueError("Negative boundary band")
    parent_manifest = json.loads((parent / "manifest.json").read_text())
    if exclude_wharf and (
        not exclude_highways
        or parent_manifest.get("road_eligibility") != "exclude-named-highways-v1"
        or parent_manifest.get("wharf_exclusions")
    ):
        raise ValueError("Wharf correction requires a highway-free, pre-Wharf parent")
    if not destination.exists():
        shutil.copytree(parent, destination)
    manifest = json.loads((parent / "manifest.json").read_text())
    manifest["parent_snapshot_id"] = manifest["snapshot_id"]
    manifest["snapshot_id"] = destination.name
    manifest["calculation"] = "curb-length-access-v1"
    if exclude_highways:
        manifest["road_eligibility"] = "exclude-named-highways-v1"
        manifest["calculation"] = "curb-length-access-road-eligibility-v1"
    if southwest_frontage and not exclude_wharf:
        raise ValueError("Southwest frontage correction requires Wharf exclusion")
    if exclude_wharf:
        manifest["wharf_exclusions"] = (
            "wharf-curb-v2" if southwest_frontage else "wharf-curb-v1"
        )
    for source in manifest["sources"]:
        if (
            hashlib.sha256(
                (parent / (source["layer"] + ".geojson")).read_bytes()
            ).hexdigest()
            != source["sha256"]
        ):
            raise ValueError("Source hash mismatch")
    for source, name in [
        (boundaries, "restricted-sites.geojson"),
        (registry, "access-registry.json"),
        (metadata, "restricted-sites-metadata.json"),
        (provenance, "restricted-sites-source.json"),
    ]:
        shutil.copy2(source, destination / name)
    manifest["access_files"] = {
        name: hashlib.sha256((destination / name).read_bytes()).hexdigest()
        for name in [
            "restricted-sites.geojson",
            "access-registry.json",
            "restricted-sites-metadata.json",
            "restricted-sites-source.json",
        ]
    }
    if bridge_policy:
        manifest["bridge_exclusions"] = "bridge-road-v1"
        manifest["calculation"] = "curb-length-access-bridges-v1"
        manifest["bridge_files"] = {}
        for file in bridge_policy.files():
            shutil.copy2(file, destination / file.name)
            manifest["bridge_files"][file.name] = hashlib.sha256(
                file.read_bytes()
            ).hexdigest()
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2))
    registry = json.loads(Path(registry).read_text())
    sites = {s["site_id"]: s for s in registry["sites"]}
    with gzip.open(parent / "results/parking.json.gz", "rt") as f:
        payload = json.load(f)
    fwd = Transformer.from_crs(4326, 26985, always_xy=True)
    inv = Transformer.from_crs(26985, 4326, always_xy=True)

    def transform(g, t):
        return shapely.transform(
            shapely.force_2d(g),
            lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])),
        )

    def projected(f):
        g = shape(f["geometry"])
        if not g.is_valid:
            g = shapely.make_valid(g)
        return shapely.set_precision(transform(g, fwd), GRID)

    restricted = []
    reviews = []
    site_geoms = []
    display_sites = []
    for feature in json.loads(Path(boundaries).read_text())["features"]:
        site = sites[feature["properties"]["GIS_ID"]]
        g = projected(feature)
        site_geoms.append((site, g))
        if site.get("geometry_kind") == "source_curbs":
            pass
        elif site["status"] == "restricted":
            restricted.append(g.buffer(-registry["boundary_review_metres"]))
            reviews.append(g.boundary.buffer(registry["boundary_review_metres"]))
        else:
            reviews.append(g.buffer(registry["boundary_review_metres"]))
        display_sites.append(
            dict(
                **site,
                geometry=mapping(
                    transform(shapely.simplify(g, 0.3, preserve_topology=True), inv)
                ),
            )
        )
    restricted = shapely.set_precision(shapely.union_all(restricted), GRID)
    review = shapely.set_precision(
        shapely.union_all(reviews).difference(restricted), GRID
    )
    clusters = sorted(payload["clusters"], key=lambda c: c["kpi"]["cluster_id"])
    byid = {
        f["properties"]["GIS_ID"]: f
        for f in json.loads((parent / "clusters.geojson").read_text())["features"]
    }
    zones = np.array(
        [projected(byid[c["kpi"]["cluster_id"]]) for c in clusters], dtype=object
    )
    tree = shapely.STRtree(zones)
    for c in clusters:
        c["curbs"] = []
    groups = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    ledger = []
    outside = []
    highways = []
    highway_rows = []
    eligible_geometries = []
    wharf_geometries = []
    wharf_rows = []
    prebridge = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    bridge_rows = []
    for feature in json.loads((parent / "curbs.geojson").read_text())["features"]:
        p = feature["properties"]
        g = projected(feature)
        used = shapely.LineString()
        cat = evidence(p)
        if exclude_highways and is_highway(p):
            highways.append(g)
            highway_rows.append(
                dict(
                    object_id=p["OBJECTID"],
                    address=p.get("BLOCK_ADDRESS_COMBINED"),
                    reason="Named highway/freeway edge; not parking supply",
                    source_length_m=g.length,
                )
            )
            continue
        if exclude_wharf and (
            is_southwest_nonparking(p) if southwest_frontage else is_wharf_nonparking(p)
        ):
            wharf_geometries.append(g)
            wharf_rows.append(
                dict(
                    object_id=p["OBJECTID"],
                    address=p.get("BLOCK_ADDRESS_COMBINED"),
                    reason=(
                        southwest_exclusion_reason(p)
                        if southwest_frontage
                        else (
                            "Wharf-facing Maine Avenue curb"
                            if is_wharf_facing_maine(p)
                            else "Wharf internal street/promenade curb"
                        )
                    )
                    + " excluded following user local observation; garage access is not curb parking",
                    source_length_m=g.length,
                )
            )
            continue
        eligible_global = bridge_policy.split(g, p)[0] if bridge_policy else g
        if exclude_highways:
            eligible_geometries.append(eligible_global)
        for idx in sorted(tree.query(g, predicate="intersects")):
            part = linear(
                shapely.difference(
                    shapely.intersection(g, zones[idx], grid_size=GRID),
                    used,
                    grid_size=GRID,
                )
            )
            if part.length < 1e-7:
                continue
            used = union([used, part])
            c = clusters[int(idx)]
            key = c["kpi"]["cluster_id"]
            road_sites = [
                site
                for site in sites.values()
                if p["OBJECTID"] in site.get("object_ids", [])
            ]
            fragments = (
                {road_sites[0]["status"]: part}
                if road_sites
                else split_access(part, restricted, review)
            )
            for status, fragment in fragments.items():
                if fragment.length < 1e-7:
                    continue
                if bridge_policy:
                    prebridge[key][status][cat].append(fragment)
                    fragment, removed, reason = bridge_policy.split(fragment, p)
                    if removed.length > 1e-7:
                        bridge_rows.append(
                            dict(
                                object_id=p["OBJECTID"],
                                cluster_id=key,
                                cluster=c["kpi"]["cluster"],
                                address=p.get("BLOCK_ADDRESS_COMBINED")
                                or "Unnamed curb",
                                access_status=status,
                                evidence=cat,
                                reason=reason,
                                length_m=removed.length,
                            )
                        )
                    if fragment.length < 1e-7:
                        continue
                groups[key][status][cat].append(fragment)
                matches = (
                    [site["site_id"] for site in road_sites]
                    if road_sites
                    else [
                        site["site_id"]
                        for site, sg in site_geoms
                        if site.get("geometry_kind") != "source_curbs"
                        and status != "candidate"
                        and sg.buffer(1.001).intersects(fragment)
                    ]
                )
                row = dict(
                    object_id=p["OBJECTID"],
                    cluster_id=key,
                    cluster=c["kpi"]["cluster"],
                    address=p.get("BLOCK_ADDRESS_COMBINED") or "Unnamed curb",
                    access_status=status,
                    site_ids=";".join(matches),
                    evidence=cat,
                    length_m=fragment.length,
                )
                ledger.append(row)
                c["curbs"].append(
                    dict(
                        object_id=p["OBJECTID"],
                        address=row["address"],
                        length_m=fragment.length,
                        source_length_m=g.length,
                        evidence=cat,
                        access_status=status,
                        site_ids=matches,
                        policy=p.get("PTP_POLICY_DESC") or "",
                        rpp_zone=p.get("RPP_ZONE") or "",
                        geometry=mapping(
                            transform(
                                shapely.simplify(fragment, 0.2, preserve_topology=True),
                                inv,
                            )
                        ),
                    )
                )
        if exclude_highways:
            outside.append(
                linear(shapely.difference(eligible_global, used, grid_size=GRID))
            )
    totals = defaultdict(float)
    rows = []
    for c in clusters:
        k = c["kpi"]
        key = k["cluster_id"]
        for status in STATUSES:
            parts = groups[key][status]
            length = union_length([g for cat in CATEGORIES for g in parts[cat]])
            k[status + "_length_m"] = length
            k[status + "_per_1000"] = (
                1000 * length / k["residents_2020"] if k["residents_2020"] else None
            )
            totals[status + "_length_m"] += length
            assigned = shapely.LineString()
            for cat in ["needs_review", "paid_policy", "permit_zone", "inventory_only"]:
                geo = linear(
                    shapely.difference(union(parts[cat]), assigned, grid_size=GRID)
                )
                assigned = union([assigned, geo])
                k[status + "_" + cat + "_length_m"] = geo.length
        if exclude_highways:
            previous_inventory = k.get("inventory_curb_length_m")
            previous_highway = k.get("highway_length_removed_m")
            previous_length = k["curb_length_m"]
            k["inventory_curb_length_m"] = k["curb_length_m"]
            k["curb_length_m"] = union_length(
                [
                    g
                    for status in STATUSES
                    for cat in CATEGORIES
                    for g in groups[key][status][cat]
                ]
            )
            k["highway_length_removed_m"] = (
                k["inventory_curb_length_m"] - k["curb_length_m"]
            )
            if exclude_wharf:
                k["wharf_baseline_curb_length_m"] = previous_length
                k["wharf_length_removed_m"] = previous_length - (
                    union_length(
                        [
                            g
                            for status in STATUSES
                            for cat in CATEGORIES
                            for g in prebridge[key][status][cat]
                        ]
                    )
                    if bridge_policy
                    else k["curb_length_m"]
                )
                k["inventory_curb_length_m"] = previous_inventory
                k["highway_length_removed_m"] = previous_highway
            k["curb_length_per_1000"] = (
                1000 * k["curb_length_m"] / k["residents_2020"]
                if k["residents_2020"]
                else None
            )
            assigned = shapely.LineString()
            for cat in ["needs_review", "paid_policy", "permit_zone", "inventory_only"]:
                geo = linear(
                    shapely.difference(
                        union(
                            [g for status in STATUSES for g in groups[key][status][cat]]
                        ),
                        assigned,
                        grid_size=GRID,
                    )
                )
                assigned = union([assigned, geo])
                k[cat + "_length_m"] = geo.length
        if bridge_policy:
            k["bridge_baseline_curb_length_m"] = union_length(
                [
                    g
                    for status in STATUSES
                    for cat in CATEGORIES
                    for g in prebridge[key][status][cat]
                ]
            )
            k["bridge_length_removed_m"] = (
                k["bridge_baseline_curb_length_m"] - k["curb_length_m"]
            )
            k["bridge_candidate_removed_m"] = (
                union_length(
                    [g for cat in CATEGORIES for g in prebridge[key]["candidate"][cat]]
                )
                - k["candidate_length_m"]
            )
        delta = sum(k[s + "_length_m"] for s in STATUSES) - k["curb_length_m"]
        k["access_partition_residual_m"] = delta
        if abs(delta) > max(0.5, k["curb_length_m"] * 1e-5):
            raise ValueError("Access partition mismatch: " + str((k["cluster"], delta)))
        totals["partition_residual_m"] += delta
        rows.append(
            {
                name: k[name]
                for name in [
                    "cluster_id",
                    "cluster",
                    "neighborhood_names",
                    "residents_2020",
                    "curb_length_m",
                    "curb_length_per_1000",
                    *[s + "_length_m" for s in STATUSES],
                    *[s + "_per_1000" for s in STATUSES],
                    *(
                        ["inventory_curb_length_m", "highway_length_removed_m"]
                        if exclude_highways
                        else []
                    ),
                    *(
                        ["wharf_baseline_curb_length_m", "wharf_length_removed_m"]
                        if exclude_wharf
                        else []
                    ),
                    *(
                        [
                            "bridge_baseline_curb_length_m",
                            "bridge_length_removed_m",
                            "bridge_candidate_removed_m",
                        ]
                        if bridge_policy
                        else []
                    ),
                ]
            }
        )
    if exclude_highways:
        payload["summary"]["inventory_lengths"] = dict(
            payload["summary"].get("inventory_lengths", payload["summary"]["lengths"])
        )
        assigned_length = sum(c["kpi"]["curb_length_m"] for c in clusters)
        outside_length = union_length(outside)
        eligible_length = union_length(eligible_geometries)
        source_length = sum(g.length for g in eligible_geometries)
        category_totals = {
            cat + "_length_m": sum(c["kpi"][cat + "_length_m"] for c in clusters)
            for cat in CATEGORIES
        }
        payload["summary"]["lengths"] = dict(
            **category_totals,
            category_residual_m=sum(category_totals.values()) - assigned_length,
            assigned_curb_length_m=assigned_length,
            partition_residual_m=assigned_length + outside_length - eligible_length,
            topology_grid_m=GRID,
            curb_length_m=eligible_length,
            outside_length_m=outside_length,
            source_record_length_m=source_length,
            duplicate_overlap_removed_m=source_length - eligible_length,
            curb_length_per_1000=1000
            * eligible_length
            / payload["summary"]["totals"]["residents"],
        )
        payload["summary"]["highway_exclusions"] = dict(
            rule="exclude-named-highways-v1",
            source_records=len(highway_rows),
            source_union_length_m=union_length(highways),
            assigned_length_removed_m=sum(
                c["kpi"]["highway_length_removed_m"] for c in clusters
            ),
            excluded_in_audit_view=True,
        )
        with (destination / "results/highway_exclusions.csv").open(
            "w", newline=""
        ) as stream:
            writer = csv.DictWriter(
                stream, fieldnames=["object_id", "address", "reason", "source_length_m"]
            )
            writer.writeheader()
            writer.writerows(highway_rows)
    if exclude_wharf:
        payload["summary"]["wharf_exclusions"] = dict(
            rule="wharf-curb-v2" if southwest_frontage else "wharf-curb-v1",
            source_records=len(wharf_rows),
            source_union_length_m=union_length(wharf_geometries),
            assigned_length_removed_m=sum(
                c["kpi"]["wharf_length_removed_m"] for c in clusters
            ),
            excluded_in_audit_view=True,
            review_date="2026-12-14",
            evidence="User local observation: no curb parking inside The Wharf; official site lists garage entrances, not street-parking eligibility.",
            evidence_url="https://www.wharfdc.com/getting-here/car-parking/",
            scope="Internal named streets and legacy Water Street blocks, plus Wharf-facing Maine Avenue source sides in blocks 600 through 1100. Opposite Maine Avenue sides and other neighboring streets preserved.",
        )
        if southwest_frontage:
            payload["summary"]["wharf_exclusions"].update(
                scope="Wharf interior, all named Maine Avenue SW sides including northwest continuation, and west-side Sixth Street source block 1000 at Arena Stage. Opposite Sixth Street and other streets remain separate.",
                evidence="User confirms temporary curb is not baseline parking, no parking directly in front of Arena Stage, and no parking along Maine Avenue north of The Wharf.",
                evidence_urls=[
                    "https://www.wharfdc.com/getting-here/car-parking/",
                    "https://www.arenastage.org/tickets/plan-your-visit/accessibility/",
                ],
            )
        with (destination / "results/wharf_exclusions.csv").open(
            "w", newline=""
        ) as stream:
            writer = csv.DictWriter(
                stream, fieldnames=["object_id", "address", "reason", "source_length_m"]
            )
            writer.writeheader()
            writer.writerows(wharf_rows)
    if bridge_policy:
        payload["summary"]["bridge_exclusions"] = dict(
            rule="bridge-road-v1",
            footprint_count=bridge_policy.provenance["footprint_count"],
            alignment_metres=bridge_policy.provenance["alignment_metres"],
            affected_source_records=len({r["object_id"] for r in bridge_rows}),
            candidate_length_removed_m=sum(
                c["kpi"]["bridge_candidate_removed_m"] for c in clusters
            ),
            all_access_length_removed_m=sum(
                c["kpi"]["bridge_length_removed_m"] for c in clusters
            ),
            grade_policy=bridge_policy.provenance["grade_policy"],
            south_capitol_scope="Source South Capitol Street blocks 0 through 2100 inclusive; bridge footprints also clip bridge portions of longer southern source records",
            excluded_in_audit_view=True,
        )
        with (destination / "results/bridge_exclusions.csv").open(
            "w", newline=""
        ) as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "object_id",
                    "cluster_id",
                    "cluster",
                    "address",
                    "access_status",
                    "evidence",
                    "reason",
                    "length_m",
                ],
            )
            writer.writeheader()
            writer.writerows(bridge_rows)
    if section_writer:
        section_writer(groups, clusters, inv)
    payload["snapshot_id"] = destination.name
    payload["source_snapshot_id"] = manifest["parent_snapshot_id"]
    payload["schema_version"] = 3
    payload["clusters"] = clusters
    payload["restricted_sites"] = display_sites
    payload["summary"]["snapshot_id"] = destination.name
    payload["summary"]["access_review"] = dict(totals)
    payload["summary"]["access_policy"] = registry["policy"]
    payload["summary"][
        "population_scope"
    ] = "Full 2020 cluster residents retained; no population subtraction or claim of verified unrestricted access outside reviewed footprints."
    payload["summary"]["access_registry"] = registry
    results = destination / "results"
    for name, records in [("curb_access", ledger), ("cluster_access", rows)]:
        with (results / (name + ".csv")).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(records[0]))
            w.writeheader()
            w.writerows(records)
    (results / "verification.json").write_text(json.dumps(payload["summary"], indent=2))
    (results / "parking.json.gz").write_bytes(
        gzip.compress(
            json.dumps(payload, separators=(",", ":"), allow_nan=False).encode(),
            mtime=0,
        )
    )
    print(json.dumps(dict(totals), indent=2))
    print(next(r for r in rows if r["cluster"] == "Cluster 9"))
    return payload


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("parent", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("boundaries", type=Path)
    p.add_argument("registry", type=Path)
    p.add_argument("metadata", type=Path)
    p.add_argument("provenance", type=Path)
    p.add_argument("--exclude-highways", action="store_true")
    p.add_argument("--exclude-wharf", action="store_true")
    p.add_argument("--exclude-southwest-frontage", action="store_true")
    p.add_argument("--bridge-data", type=Path)
    a = p.parse_args()
    build(
        a.parent,
        a.destination,
        a.boundaries,
        a.registry,
        a.metadata,
        a.provenance,
        exclude_highways=a.exclude_highways,
        exclude_wharf=a.exclude_wharf,
        southwest_frontage=a.exclude_southwest_frontage,
        bridge_data=a.bridge_data,
    )
