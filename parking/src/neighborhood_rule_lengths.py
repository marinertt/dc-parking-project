"""Deduplicate rule geometry, then allocate its length to planning clusters."""

from collections import defaultdict
import shapely
from curb_rule_lengths import summarize, GRID, SELECTED, BLOCKED


def per_1000(length, population):
    return length * 1000 / population if population and population > 0 else None


def neighborhood_summaries(records, neighborhoods):
    polygons = [n["geometry"] for n in neighborhoods]
    tree = shapely.STRtree(polygons)
    groups = defaultdict(lambda: defaultdict(list))
    for r in records:
        groups[r["key"]][r["category"]].append(r["geometry"])
    buckets = [defaultdict(float) for n in neighborhoods]
    face_keys = [set() for n in neighborhoods]
    outside = defaultdict(float)

    def union(parts):
        return (
            shapely.union_all(parts, grid_size=GRID) if parts else shapely.LineString()
        )

    for key, by_category in groups.items():
        categories = {c: union(parts) for c, parts in by_category.items()}
        selected = union([g for c, g in categories.items() if c in SELECTED])
        blocked = union([g for c, g in categories.items() if c in BLOCKED])
        metric_geometries = dict(
            categories,
            combined_unique_length_m=selected,
            overlap_with_all_week_or_reserved_m=shapely.intersection(
                selected, blocked, grid_size=GRID
            ),
        )
        for metric, line in metric_geometries.items():
            if line.is_empty:
                continue
            remaining = line
            for i in sorted(tree.query(line, predicate="intersects")):
                i = int(i)
                part = remaining.intersection(polygons[i])
                if part.length > 0:
                    buckets[i][metric] += part.length
                    face_keys[i].add(key)
                remaining = remaining.difference(polygons[i])
            outside[metric] += remaining.length
    city = summarize(records)
    results = []
    for n, metrics, keys in zip(neighborhoods, buckets, face_keys):
        combined = metrics["combined_unique_length_m"]
        overlap = metrics["overlap_with_all_week_or_reserved_m"]
        remaining = max(0.0, combined - overlap)
        population = n["residents_2020"]
        results.append(
            dict(
                cluster_id=n["cluster_id"],
                cluster=n["cluster"],
                neighborhood_names=n["neighborhood_names"],
                residents_2020=population,
                combined_unique_length_m=combined,
                overlap_with_all_week_or_reserved_m=overlap,
                selected_length_without_blocked_overlap_m=remaining,
                category_lengths_m={
                    k: v
                    for k, v in metrics.items()
                    if k
                    not in [
                        "combined_unique_length_m",
                        "overlap_with_all_week_or_reserved_m",
                    ]
                },
                blockface_groups=len(keys),
                combined_metres_per_1000=per_1000(combined, population),
                without_blocked_overlap_metres_per_1000=per_1000(remaining, population),
            )
        )
    assigned = sum(n["combined_unique_length_m"] for n in results)
    residual = (
        assigned
        + outside["combined_unique_length_m"]
        - city["combined_unique_length_m"]
    )
    if abs(residual) > 0.01:
        raise ValueError(f"Neighborhood allocation residual exceeds 1 cm: {residual}")
    return results, {
        "assigned_combined_length_m": assigned,
        "unassigned_combined_length_m": outside["combined_unique_length_m"],
        "combined_length_residual_m": residual,
        "population_2020": sum(n["residents_2020"] or 0 for n in results),
        "boundary_allocation": "Deduplicate geometry per face/route/side before clipping to clusters. Shared boundary pieces assigned once in stable cluster order. Unassigned geometry retained separately.",
        "population_source": "Same frozen 2020 Census planning-cluster population as the existing Parking map.",
    }
