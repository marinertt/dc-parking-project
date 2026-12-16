"""Projected length of selected posted-rule geometry, deduplicated per face."""

from collections import defaultdict
import shapely

SELECTED = {
    "permitted_with_conditions",
    "event_restriction",
    "scheduled_restriction",
    "unknown",
}
BLOCKED = {"prohibited", "reserved_special_use"}
GRID = 0.01


def summarize(records):
    groups = defaultdict(lambda: defaultdict(list))
    for row in records:
        # Geometry is already projected and clipped by the map's exclusion mask.
        groups[row["key"]][row["category"]].append(row["geometry"])
    totals = defaultdict(float)
    combined = overlap = 0.0

    def union(parts):
        return (
            shapely.union_all(parts, grid_size=GRID) if parts else shapely.LineString()
        )

    for by_category in groups.values():
        unions = {category: union(parts) for category, parts in by_category.items()}
        for category, g in unions.items():
            totals[category] += g.length
        selected = union([g for c, g in unions.items() if c in SELECTED])
        blocked = union([g for c, g in unions.items() if c in BLOCKED])
        combined += selected.length
        overlap += shapely.intersection(selected, blocked, grid_size=GRID).length
    return {
        "selected_categories": sorted(SELECTED),
        "combined_unique_length_m": combined,
        "category_lengths_m": dict(totals),
        "overlap_with_all_week_or_reserved_m": overlap,
        "selected_length_without_blocked_overlap_m": max(0.0, combined - overlap),
        "blockface_groups": len(groups),
        "projection": "EPSG:26985",
        "precision_metres": GRID,
        "method": "Union clipped zone geometries within blockface key, route ID, and street side; union selected categories together before summing. Opposite faces stay separate.",
        "interpretation": "Mapped rule-zone reference length, including unknown rules; not verified physical parking supply or present legal permission. Category subtotals overlap and must not be added.",
    }
