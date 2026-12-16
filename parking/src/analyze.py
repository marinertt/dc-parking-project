"""Audit a frozen parking snapshot and build non-additive neighborhood indicators."""

from pathlib import Path
from collections import Counter, defaultdict
from statistics import median, quantiles
import argparse, csv, gzip, hashlib, json, math, random
import numpy as np
import shapely
from shapely.geometry import shape, mapping
from pyproj import Transformer

UNASSIGNED = "unassigned"
SEED = 20261210


def quantity(value):
    if value is None or value == "":
        return "missing", None
    if isinstance(value, bool):
        return "invalid", None
    try:
        n = float(value)
    except (ValueError, TypeError):
        return "invalid", None
    if not math.isfinite(n) or n < 0 or not n.is_integer():
        return "invalid", None
    return ("positive" if n > 0 else "zero"), int(n)


def rate(spaces, residents):
    return (
        1000 * spaces / residents
        if spaces is not None and residents is not None and residents > 0
        else None
    )


def csvwrite(path, rows, fields=None):
    fields = fields or list(rows[0]) if rows else fields or []
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def analyze(snapshot, output=None):
    snapshot = Path(snapshot)
    output = Path(output or snapshot / "results")
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((snapshot / "manifest.json").read_text())
    datasets = {}
    for source in manifest["sources"]:
        p = snapshot / (source["layer"] + ".geojson")
        if hashlib.sha256(p.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError("Input hash mismatch: " + source["layer"])
        metadata = snapshot / (source["layer"] + "-metadata.json")
        if (
            hashlib.sha256(metadata.read_bytes()).hexdigest()
            != source["metadata_sha256"]
        ):
            raise ValueError("Metadata hash mismatch")
        rows = json.loads(p.read_text())["features"]
        oid = source["object_id_field"]
        ids = [row["properties"][oid] for row in rows]
        if len(set(ids)) != len(rows) or len(rows) != source["expected"]:
            raise ValueError("ID/count mismatch")
        datasets[source["layer"]] = rows
    for name, digest in manifest.get("auxiliary_files", {}).items():
        if hashlib.sha256((snapshot / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Auxiliary source hash mismatch")
    block_ids = [str(f["properties"].get("GEOID") or "") for f in datasets["blocks"]]
    if any(not key for key in block_ids) or len(set(block_ids)) != len(block_ids):
        raise ValueError("Missing/duplicate Census GEOID")
    transformer = Transformer.from_crs(4326, 26985, always_xy=True)

    def projected(f):
        if not f.get("geometry"):
            return None
        g = shapely.force_2d(shape(f["geometry"]))
        if g.is_empty:
            return None
        if not g.is_valid:
            g = shapely.make_valid(g)
        return shapely.transform(
            g, lambda c: np.column_stack(transformer.transform(c[:, 0], c[:, 1]))
        )

    clusters = datasets["clusters"]
    keys = [f["properties"]["GIS_ID"] for f in clusters]
    labels = [f["properties"]["NAME"] for f in clusters]
    if (
        any(not k for k in keys)
        or len(set(keys)) != len(keys)
        or len(set(labels)) != len(labels)
    ):
        raise ValueError("Invalid cluster keys/labels")
    zones = np.asarray([projected(f) for f in clusters], dtype=object)
    if any(g is None or g.area <= 0 for g in zones):
        raise ValueError("Missing cluster geometry")
    tree = shapely.STRtree(zones)
    info = {
        k: dict(
            cluster_id=k,
            cluster=f["properties"]["NAME"],
            neighborhood_names=f["properties"].get("NBH_NAMES") or "",
        )
        for k, f in zip(keys, clusters)
    }

    def assign(g):
        if g is None or g.is_empty:
            return UNASSIGNED, "missing_geometry"
        if g.geom_type == "Point":
            p = g
        elif g.geom_type in ("LineString", "MultiLineString"):
            line = (
                max(g.geoms, key=lambda x: x.length)
                if g.geom_type == "MultiLineString"
                else g
            )
            p = line.interpolate(0.5, normalized=True)
        else:
            p = g.representative_point()
        hits = tree.query(p, predicate="intersects")
        return (
            (keys[int(hits[0])], "assigned")
            if len(hits) == 1
            else (UNASSIGNED, "boundary_tie" if len(hits) else "outside")
        )

    stats = defaultdict(Counter)
    addresses = defaultdict(set)
    ledger = []
    display = {k: {"licenses": [], "curbs": [], "rpp": []} for k in keys}
    frame = defaultdict(list)
    duplicate_ids = []
    seen = defaultdict(set)
    outliers = []
    curb_lengths = {}
    curb_alloc = defaultdict(float)
    boundary_curbs = []
    crossing_blocks = []
    for layer in ["blocks", "licenses", "curbs", "meters", "rpp"]:
        for f in datasets[layer]:
            p = f["properties"]
            g = projected(f)
            key, why = assign(g)
            s = stats[key]
            s[layer] += 1
            status, n = (
                quantity(p.get("PARKING_SPACES"))
                if layer in ("curbs", "meters")
                else ("not_applicable", None)
            )
            stable = str(p.get("GLOBALID") or "")
            if stable and stable in seen[layer]:
                duplicate_ids.append(
                    dict(layer=layer, globalid=stable, object_id=p["OBJECTID"])
                )
            if stable:
                seen[layer].add(stable)
            row = dict(
                layer=layer,
                object_id=p["OBJECTID"],
                stable_id=stable,
                cluster_id=key,
                cluster=info.get(key, {}).get("cluster", "Unassigned"),
                assignment=why,
                count_status=status,
                reported_spaces=n,
                block_geoid=str(p.get("GEOID") or ""),
            )
            ledger.append(row)
            if layer == "blocks":
                pop = p["POP100"]
                if not isinstance(pop, int) or pop < 0:
                    raise ValueError("Invalid block population")
                s["residents"] += pop
                frame[key].append((str(p["GEOID"]), p["OBJECTID"]))
                if g is not None and len(tree.query(g, predicate="intersects")) > 1:
                    crossing_blocks.append(
                        dict(block_geoid=str(p["GEOID"]), cluster_id=key)
                    )
            if layer == "licenses":
                addr = " ".join((p.get("PREMISEADDRESS") or "").upper().split())
                if addr:
                    addresses[key].add(addr)
                if key != UNASSIGNED:
                    display[key]["licenses"].append(
                        dict(
                            object_id=p["OBJECTID"],
                            address=p.get("PREMISEADDRESS") or "Address missing",
                            operator=p.get("ENTITYTRADENAME") or "",
                            geometry=f["geometry"],
                        )
                    )
            if layer in ("curbs", "meters"):
                s[layer + "_" + status] += 1
                if status == "positive":
                    s[layer + "_reported"] += n
            if layer == "curbs":
                if status == "positive":
                    outliers.append(
                        (n, p["OBJECTID"], p.get("BLOCK_ADDRESS_COMBINED") or "")
                    )
                if key != UNASSIGNED:
                    display[key]["curbs"].append(
                        dict(
                            object_id=p["OBJECTID"],
                            address=p.get("BLOCK_ADDRESS_COMBINED") or "Unnamed curb",
                            spaces=n,
                            status=status,
                            policy=p.get("PTP_POLICY_DESC") or "",
                            rpp_zone=p.get("RPP_ZONE") or "",
                            geometry=mapping(
                                shapely.simplify(
                                    shapely.force_2d(shape(f["geometry"])),
                                    0.000005,
                                    preserve_topology=True,
                                )
                            ),
                        )
                    )
                if g is not None:
                    curb_lengths[p["OBJECTID"]] = g.length
                    hits = tree.query(g, predicate="intersects")
                    fractions = []
                    for idx in hits:
                        length = g.intersection(zones[idx]).length
                        if length > 1e-6:
                            fractions.append(
                                (keys[int(idx)], length / g.length if g.length else 0)
                            )
                    if len(fractions) > 1:
                        boundary_curbs.append(
                            dict(object_id=p["OBJECTID"], clusters=len(fractions))
                        )
                    # Alternative allocation is sensitivity only, assumes uniform stall density.
                    total = sum(v for k, v in fractions)
                    if total > 1.00001:
                        raise ValueError("Overlapping cluster allocation")
                    if status == "positive":
                        for k, v in fractions:
                            curb_alloc[k] += n * v
            if layer == "rpp" and key != UNASSIGNED:
                display[key]["rpp"].append(
                    dict(
                        object_id=p["OBJECTID"],
                        address=p.get("BLOCK_NAME") or "",
                        side=p.get("RPPSIDE"),
                        lanes=p.get("TOTALPARKINGLANES"),
                        geometry=mapping(
                            shapely.simplify(
                                shapely.force_2d(shape(f["geometry"])),
                                0.000005,
                                preserve_topology=True,
                            )
                        ),
                    )
                )
    totals = sum(stats.values(), Counter())
    if totals["residents"] != 689545:
        raise ValueError("2020 Census benchmark failed")
    for layer in ["curbs", "meters"]:
        if (
            sum(
                totals[layer + "_" + state]
                for state in ["positive", "zero", "missing", "invalid"]
            )
            != totals[layer]
        ):
            raise ValueError("Quantity reconciliation failed")
    if duplicate_ids:
        raise ValueError("Duplicate stable IDs; review before release")
    rows = []
    for key in keys + ([UNASSIGNED] if UNASSIGNED in stats else []):
        s = stats[key]
        curb = s["curbs_reported"] if s["curbs_positive"] or s["curbs_zero"] else None
        rows.append(
            {
                **info.get(
                    key,
                    dict(
                        cluster_id=key,
                        cluster="Unassigned",
                        neighborhood_names="Outside/boundary/missing geometry",
                    ),
                ),
                "residents_2020": s["residents"],
                "license_records": s["licenses"],
                "distinct_license_addresses": len(addresses[key]),
                "curb_records": s["curbs"],
                **{
                    "curb_" + v: s["curbs_" + v]
                    for v in ["positive", "zero", "missing", "invalid"]
                },
                "curb_spaces_reported": curb,
                "curb_positive_pct": (
                    100 * s["curbs_positive"] / s["curbs"] if s["curbs"] else None
                ),
                "curb_nonmissing_pct": (
                    100 * (s["curbs_positive"] + s["curbs_zero"]) / s["curbs"]
                    if s["curbs"]
                    else None
                ),
                "reported_curb_spaces_per_1000": rate(curb, s["residents"]),
                "meter_assets": s["meters"],
                "meter_spaces_reported": (
                    s["meters_reported"]
                    if s["meters_positive"] or s["meters_zero"]
                    else None
                ),
                "verified_public_capacity": None,
                "observed_vacancies": None,
            }
        )
    positives = sorted(x[0] for x in outliers)
    q1, _, q3 = quantiles(positives, n=4, method="inclusive")
    fence = q3 + 1.5 * (q3 - q1)
    flagged = [
        dict(
            object_id=oid,
            address=a,
            reported_spaces=n,
            length_m=curb_lengths[oid],
            review="Unverified publisher count; retained in reported totals",
        )
        for n, oid, a in outliers
        if n > fence
    ]
    rng = random.Random(SEED)
    sample = []
    for key in sorted(frame):
        if key == UNASSIGNED:
            continue
        population = sorted(frame[key])
        n = min(3, len(population))
        sample.extend(
            dict(
                cluster_id=key,
                block_geoid=geoid,
                object_id=oid,
                frame_size=len(population),
                sample_size=n,
                design_weight=len(population) / n,
                field_status="not_visited",
            )
            for geoid, oid in rng.sample(population, n)
        )
    sensitivity = [
        dict(
            cluster_id=r["cluster_id"],
            cluster=r["cluster"],
            midpoint_spaces=r["curb_spaces_reported"],
            length_allocated_spaces=curb_alloc[r["cluster_id"]],
            difference=curb_alloc[r["cluster_id"]] - (r["curb_spaces_reported"] or 0),
        )
        for r in rows
        if r["cluster_id"] != UNASSIGNED
    ]
    summary = dict(
        snapshot_id=manifest["snapshot_id"],
        sources=manifest["sources"],
        extracted_at=manifest["completed_at"],
        totals=dict(totals),
        assignment_outcomes={
            layer: dict(Counter(x["assignment"] for x in ledger if x["layer"] == layer))
            for layer in ["blocks", "licenses", "curbs", "meters", "rpp"]
        },
        distinct_license_addresses=len(set().union(*addresses.values())),
        outliers=dict(
            median=median(positives),
            upper_fence=fence,
            flagged=len(flagged),
            maximum=max(positives),
        ),
        field_sample_size=len(sample),
        boundary_sensitivity=dict(
            crossing_curb_records=len(boundary_curbs),
            blocks_touching_multiple_clusters=len(crossing_blocks),
        ),
        population_benchmark=dict(
            value=689545,
            source="https://www2.census.gov/programs-surveys/decennial/2020/data/apportionment/apportionment-2020-table02.pdf",
        ),
        verified_public_capacity=None,
        observed_vacancies=None,
    )
    for name, content in [
        ("cluster_kpis", rows),
        ("assignments", ledger),
        ("large_curb_counts", flagged),
        ("field_audit_sample", sample),
        ("boundary_sensitivity", sensitivity),
    ]:
        csvwrite(output / (name + ".csv"), content)
    (output / "verification.json").write_text(json.dumps(summary, indent=2))
    payload = dict(
        schema_version=1,
        snapshot_id=manifest["snapshot_id"],
        summary=summary,
        clusters=[
            dict(
                kpi=row,
                geometry=mapping(
                    shapely.simplify(
                        shapely.force_2d(
                            shape(clusters[keys.index(row["cluster_id"])]["geometry"])
                        ),
                        0.00001,
                        preserve_topology=True,
                    )
                ),
                **display[row["cluster_id"]],
            )
            for row in rows
            if row["cluster_id"] != UNASSIGNED
        ],
        unassigned=[x for x in ledger if x["cluster_id"] == UNASSIGNED],
    )
    (output / "parking.json.gz").write_bytes(
        gzip.compress(
            json.dumps(payload, separators=(",", ":"), allow_nan=False).encode(),
            mtime=0,
        )
    )
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "snapshot_id",
                    "totals",
                    "assignment_outcomes",
                    "outliers",
                    "field_sample_size",
                    "boundary_sensitivity",
                ]
            },
            indent=2,
        )
    )
    return summary, rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("snapshot", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    analyze(a.snapshot, a.output)
