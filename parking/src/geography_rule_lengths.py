"""Population denominators and rule lengths for official ward/ANC polygons."""

from pathlib import Path
from collections import Counter
import json, hashlib
import shapely
from neighborhood_rule_lengths import neighborhood_summaries
from smd_population import read_population


def assign_block_population(blocks, areas, project):
    polygons = [a["geometry"] for a in areas]
    tree = shapely.STRtree(polygons)
    counts = Counter()
    ledger = []
    unassigned = 0
    seen = set()
    for feature in blocks:
        p = feature["properties"]
        geoid = p["GEOID"]
        pop = p["POP100"]
        if geoid in seen:
            raise ValueError("Duplicate Census block " + geoid)
        seen.add(geoid)
        if not isinstance(pop, int) or pop < 0:
            raise ValueError("Invalid Census block population")
        g = project(feature["geometry"])
        point = g.representative_point()
        hits = sorted(tree.query(point, predicate="intersects"))
        method = "representative_point"
        if len(hits) != 1:
            candidates = sorted(tree.query(g, predicate="intersects"))
            overlaps = [
                (g.intersection(polygons[int(i)]).area, int(i)) for i in candidates
            ]
            overlaps.sort(key=lambda x: (-x[0], x[1]))
            hits = [overlaps[0][1]] if overlaps and overlaps[0][0] > 0 else []
            method = "largest_intersection_fallback" if hits else "unassigned"
        index = int(hits[0]) if hits else None
        if index is None:
            unassigned += pop
        else:
            counts[areas[index]["cluster_id"]] += pop
        ledger.append(
            dict(
                geoid=geoid,
                population_2020=pop,
                area_id=areas[index]["cluster_id"] if index is not None else None,
                method=method,
            )
        )
    total = sum(f["properties"]["POP100"] for f in blocks)
    if sum(counts.values()) + unassigned != total:
        raise ValueError("Population does not reconcile")
    if unassigned:
        raise ValueError("Populated blocks outside geography: " + str(unassigned))
    for a in areas:
        a["residents_2020"] = counts[a["cluster_id"]]
    return {
        "total_population_2020": total,
        "assigned_population_2020": sum(counts.values()),
        "unassigned_population_2020": unassigned,
        "block_count": len(blocks),
        "methods": dict(Counter(r["method"] for r in ledger)),
        "population_assignment": "Whole 2020 Census blocks assigned by projected representative point; largest polygon overlap is a fallback for absent/multiple point hits.",
    }, ledger


def build_geographies(data, records, project):
    data = Path(data)
    folder = data / "geographies-20261216"
    manifest = json.loads((folder / "manifest.json").read_text())
    blocks = json.loads(
        (data / "20261214-bridge-exclusions/blocks.geojson").read_text()
    )["features"]
    features = {}
    audits = {}
    ledgers = {}
    for kind, filename, id_field in [
        ("ward", "wards.geojson", "WARD_ID"),
        ("anc", "ancs.geojson", "ANC_ID"),
        ("smd", "smds.geojson", "SMD_ID"),
    ]:
        source = folder / filename
        if (
            hashlib.sha256(source.read_bytes()).hexdigest()
            != manifest["files"][filename]["sha256"]
        ):
            raise ValueError("Boundary input hash mismatch")
        raw = json.loads(source.read_text())["features"]
        raw.sort(key=lambda f: str(f["properties"][id_field]))
        areas = []
        for f in raw:
            p = f["properties"]
            name = ({"ward": "Ward ", "anc": "ANC ", "smd": "SMD "}[kind]) + str(
                p[id_field]
            )
            g = project(f["geometry"])
            if not g.is_valid:
                g = shapely.make_valid(g)
            areas.append(
                dict(
                    cluster_id=kind + ":" + str(p[id_field]),
                    cluster=name,
                    neighborhood_names=name,
                    residents_2020=0,
                    geometry=g,
                )
            )
        population, ledger = assign_block_population(blocks, areas, project)
        if kind == "smd":
            published_file = folder / "smd-population.xlsx"
            if (
                hashlib.sha256(published_file.read_bytes()).hexdigest()
                != manifest["files"]["smd-population.xlsx"]["sha256"]
            ):
                raise ValueError("Published SMD population hash mismatch")
            published, cells = read_population(
                published_file, [f["properties"]["SMD_ID"] for f in raw]
            )
            differences = []
            for a, f in zip(areas, raw):
                key = f["properties"]["SMD_ID"]
                model = a["residents_2020"]
                a["residents_2020"] = published[key]
                if model != published[key]:
                    differences.append(
                        dict(
                            smd_id=key,
                            block_allocated_population=model,
                            published_population=published[key],
                            difference=published[key] - model,
                        )
                    )
            population = dict(
                population,
                denominator="Official published 2020 SMD population; block assignment retained only for comparison",
                published_source=manifest["files"]["smd-population.xlsx"],
                published_population_total=sum(published.values()),
                block_allocation_differences=differences,
                source_cells=cells,
            )
        summaries, audit = neighborhood_summaries(records, areas)
        for s in summaries:
            s.update(
                geography_kind=kind,
                area_id=s["cluster_id"],
                area_name=s["cluster"],
                boundary_vintage="2022" if kind == "ward" else "2023",
            )
        if kind == "smd":
            for s, f in zip(summaries, raw):
                s.update(
                    parent_anc=f["properties"]["ANC_ID"],
                    population_basis="Published Office of Planning 2020 SMD Census total",
                )
        features[kind] = [
            dict(type="Feature", geometry=f["geometry"], properties=s)
            for f, s in zip(raw, summaries)
        ]
        audit.update(
            population_assignment=population,
            boundary_source=manifest["files"][filename],
            population_source=(
                "Office of Planning published 2020 SMD population"
                if kind == "smd"
                else "Frozen 2020 Census block POP100, allocated to official "
                + kind
                + " polygons"
            ),
        )
        audits[kind] = audit
        ledgers[kind] = ledger
    return features, audits, ledgers


def attach_area_memberships(records, geographies):
    """Tag native zone extents for display filtering; totals still use clipped lines."""
    from shapely.geometry import shape

    lines = [shape(f["geometry"]) for f in records]
    for f in records:
        f["properties"]["area_ids"] = {kind: [] for kind in geographies}
    for kind, features in geographies.items():
        polygons = [shapely.make_valid(shape(f["geometry"])) for f in features]
        tree = shapely.STRtree(polygons)
        pairs = tree.query(lines, predicate="intersects")
        for record_index, area_index in zip(*pairs):
            records[int(record_index)]["properties"]["area_ids"][kind].append(
                features[int(area_index)]["properties"]["cluster_id"]
            )
