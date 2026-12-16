"""Estimate side-specific land-use frontage from DC parcel polygons.

Requires Shapely 2.1+ (and its NumPy dependency) only for classification.
Cached classifications and the map build use the standard library.
"""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
import shapely
from shapely.geometry import shape

from build_heatmap import xy, R, COS

ROOT = Path(__file__).resolve().parent
CATEGORIES = ("residential", "commercial", "mixed", "other", "unknown")
SPACING = 5.0
RAY_LIMIT = 30.0
TIE_DISTANCE = 0.25


def use_category(primary):
    if primary is None or not str(primary).strip():
        return "unknown"
    if primary in {
        "Institutional",
        "Industrial",
        "Religious",
        "Recreational",
        "Vacant",
        "Other",
    }:
        return "other"
    return {
        "Residential": "residential",
        "Commercial": "commercial",
        "Mixed": "mixed",
    }.get(primary, "unknown")


def samples(paths, side, spacing=SPACING):
    """Equal-length bins along each component; outward normal follows source side."""
    if side not in ("Left", "Right"):
        return None
    points = []
    normals = []
    weights = []
    for path in paths:
        if len(path) < 2:
            continue
        line = shapely.LineString(path)
        length = line.length
        if length < 0.01:
            continue
        n = max(1, math.ceil(length / spacing))
        distances = (np.arange(n) + 0.5) * length / n
        p = shapely.get_coordinates(shapely.line_interpolate_point(line, distances))
        a = shapely.get_coordinates(
            shapely.line_interpolate_point(line, np.maximum(0, distances - 0.25))
        )
        b = shapely.get_coordinates(
            shapely.line_interpolate_point(line, np.minimum(length, distances + 0.25))
        )
        direction = b - a
        norm = np.linalg.norm(direction, axis=1)
        normal = np.column_stack((-direction[:, 1], direction[:, 0]))
        normal /= np.maximum(norm, 1e-12)[:, None]
        if side == "Right":
            normal = -normal
        points.extend(p)
        normals.extend(normal)
        weights.extend([length / n] * n)
    if not points:
        return None
    return np.array(points), np.array(normals), np.array(weights)


def summarize(totals, conflict_m=0, far_m=0, parcel_count=0):
    total = sum(totals.values())
    if total <= 0:
        return dict(
            category="unknown",
            confidence="uncertain",
            frontage_pct={c: (100.0 if c == "unknown" else 0.0) for c in CATEGORIES},
            coverage_pct=0.0,
            length_m=0.0,
            parcel_count=0,
            flags=["no_usable_curb_geometry"],
        )
    # Allocate tenths using largest remainders: rounding several categories
    # independently can otherwise create a negative unknown share.
    raw = {c: totals.get(c, 0) * 1000 / total for c in CATEGORIES}
    tenths = {c: math.floor(raw[c]) for c in CATEGORIES}
    for c in sorted(CATEGORIES, key=lambda c: -(raw[c] - tenths[c]))[
        : 1000 - sum(tenths.values())
    ]:
        tenths[c] += 1
    pct = {c: tenths[c] / 10 for c in CATEGORIES}
    coverage = 100 - pct["unknown"]
    flags = []
    category = "unknown"
    if coverage < 70:
        flags.append("limited_parcel_coverage")
    elif pct["mixed"] >= 20 or (pct["residential"] >= 20 and pct["commercial"] >= 20):
        category = "mixed"
    elif pct["residential"] >= 70:
        category = "residential"
    elif pct["commercial"] >= 70:
        category = "commercial"
    elif pct["other"] >= 70:
        category = "other"
    else:
        flags.append("no_dominant_use")
    if conflict_m / total > 0.05:
        flags.append("conflicting_parcel_uses")
    if far_m / total > 0.2:
        flags.append("many_parcels_over_20m_from_curb")
    if 70 <= coverage < 85:
        flags.append("partial_parcel_coverage")
    return dict(
        category=category,
        confidence="uncertain" if flags or category == "unknown" else "higher",
        frontage_pct=pct,
        coverage_pct=round(coverage, 1),
        length_m=round(total, 1),
        parcel_count=parcel_count,
        flags=flags,
    )


class ParcelIndex:
    def __init__(self, features):
        geometries = []
        categories = []
        ids = []
        skipped = 0
        repaired = 0
        for f in features:
            if not f.get("geometry"):
                skipped += 1
                continue
            g = shape(f["geometry"])
            if g.is_empty:
                skipped += 1
                continue
            if not g.is_valid:
                g = shapely.make_valid(g)
                repaired += 1
            if g.area <= 0:
                skipped += 1
                continue
            geometries.append(g)
            categories.append(use_category(f["properties"].get("PRIMARYLU")))
            ids.append(f["properties"]["OBJECTID"])
        self.geometries = shapely.transform(
            np.array(geometries, dtype=object),
            lambda c: np.column_stack(
                (np.deg2rad(c[:, 0] + 77) * R * COS, np.deg2rad(c[:, 1] - 38.9) * R)
            ),
        )
        self.categories = np.array(categories, dtype=object)
        self.ids = np.array(ids)
        self.tree = shapely.STRtree(self.geometries)
        self.quality = dict(
            geometries=len(geometries), skipped=skipped, repaired=repaired
        )

    def assign(self, points, normals):
        """First parcel on an outward ray; never seek a closer parcel behind curb."""
        starts = points + normals * 0.25
        ends = points + normals * RAY_LIMIT
        rays = shapely.linestrings(np.stack((starts, ends), axis=1))
        ray_indices, parcel_indices = self.tree.query(rays, predicate="intersects")
        n = len(points)
        result = np.full(n, "unknown", dtype=object)
        conflicts = np.zeros(n, dtype=bool)
        nearest = np.full(n, np.inf)
        parcel = np.full(n, -1, dtype=int)
        if not len(ray_indices):
            return result, conflicts, nearest, parcel
        intersections = shapely.intersection(
            rays[ray_indices], self.geometries[parcel_indices]
        )
        distances = shapely.distance(shapely.points(points[ray_indices]), intersections)
        # Stable ID breaks ties deterministically without preferring a use class.
        order = np.lexsort((self.ids[parcel_indices], distances, ray_indices))
        sorted_rays = ray_indices[order]
        first = np.r_[True, sorted_rays[1:] != sorted_rays[:-1]]
        chosen = order[first]
        ri = ray_indices[chosen]
        pi = parcel_indices[chosen]
        nearest[ri] = distances[chosen]
        parcel[ri] = pi
        result[ri] = self.categories[pi]
        tied = distances <= nearest[ray_indices] + TIE_DISTANCE
        differing = tied & (self.categories[parcel_indices] != result[ray_indices])
        conflicts[ray_indices[differing]] = True
        result[conflicts] = "unknown"
        return result, conflicts, nearest, parcel


def classify(faces, parcel_features):
    index = ParcelIndex(parcel_features)
    print("Parcel geometry:", index.quality, flush=True)
    results = {}
    for start in range(0, len(faces), 500):
        chunk = faces[start : start + 500]
        point_arrays = []
        normal_arrays = []
        weight_arrays = []
        sizes = []
        for face in chunk:
            a = face["attributes"]
            paths = [[xy(*p) for p in path] for path in face["geometry"]["paths"]]
            sampled = samples(paths, a.get("SIDE"))
            if sampled is None:
                sizes.append(0)
                continue
            points, normals, weights = sampled
            point_arrays.append(points)
            normal_arrays.append(normals)
            weight_arrays.append(weights)
            sizes.append(len(points))
        if point_arrays:
            points = np.concatenate(point_arrays)
            normals = np.concatenate(normal_arrays)
            weights = np.concatenate(weight_arrays)
            assigned, conflict, nearest, parcel = index.assign(points, normals)
        offset = 0
        for face, size in zip(chunk, sizes):
            if not size:
                result = summarize({})
            else:
                end = offset + size
                w = weights[offset:end]
                a = assigned[offset:end]
                totals = {c: float(w[a == c].sum()) for c in CATEGORIES}
                result = summarize(
                    totals,
                    float(w[conflict[offset:end]].sum()),
                    float(
                        w[
                            (nearest[offset:end] > 20)
                            & np.isfinite(nearest[offset:end])
                        ].sum()
                    ),
                    len(set(parcel[offset:end][parcel[offset:end] >= 0])),
                )
                offset = end
            results[face["attributes"]["BLOCKFACEKEY"]] = result
        if start % 5000 == 0:
            print(
                f"Classified {min(start+500,len(faces)):,}/{len(faces):,} curb segments",
                flush=True,
            )
    return results, index.quality


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=ROOT / "inputs")
    parser.add_argument(
        "--faces", type=Path, help="Override cached blockfaces.json location"
    )
    args = parser.parse_args()
    started = time.time()
    faces_path = args.faces or args.inputs / "blockfaces.json"
    parcel_path = args.inputs / "landuse.geojson"
    faces = json.loads(faces_path.read_text())
    parcels = json.loads(parcel_path.read_text())["features"]
    results, quality = classify(faces, parcels)
    meta = dict(
        source=json.loads((args.inputs / "landuse_manifest.json").read_text()),
        blockfaces_sha256=hashlib.sha256(faces_path.read_bytes()).hexdigest(),
        method="same-side outward rays from equal-length curb bins; first intersected land-use parcel",
        sample_spacing_metres=SPACING,
        maximum_outward_metres=RAY_LIMIT,
        conflict_tolerance_metres=TIE_DISTANCE,
        minimum_known_frontage_pct=70,
        dominant_frontage_pct=70,
        mixed_parcel_frontage_pct=20,
        residential_and_commercial_mix_pct_each=20,
        geometry_quality=quality,
        categories=dict(Counter(r["category"] for r in results.values())),
        uncertain=sum(r["confidence"] == "uncertain" for r in results.values()),
        caveat="Estimated parcel-use frontage, not building occupancy or a ground-floor business survey.",
    )
    output = args.inputs / "blockface_landuse.json"
    output.write_text(
        json.dumps(dict(meta=meta, features=results), separators=(",", ":"))
    )
    with (args.inputs / "blockface_landuse.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "blockface_id",
                "land_use",
                "confidence",
                "known_frontage_pct",
                "length_m",
                "parcel_count",
                *[f"{c}_pct" for c in CATEGORIES],
                "flags",
            ]
        )
        for fid, r in results.items():
            writer.writerow(
                [
                    fid,
                    r["category"],
                    r["confidence"],
                    r["coverage_pct"],
                    r["length_m"],
                    r["parcel_count"],
                    *[r["frontage_pct"][c] for c in CATEGORIES],
                    "; ".join(r["flags"]),
                ]
            )
    print(json.dumps(meta, indent=2))
    print("Classification seconds:", round(time.time() - started, 1))


if __name__ == "__main__":
    main()
