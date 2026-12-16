"""Disjoint native route intervals for selectable, measurable curb-rule sections."""

from collections import defaultdict, Counter
import math, shapely
from shapely.geometry import LineString, MultiLineString
from shapely.ops import substring

BITS = {
    "permitted_with_conditions": 1,
    "scheduled_restriction": 2,
    "event_restriction": 4,
    "unknown": 8,
    "prohibited": 16,
    "reserved_special_use": 32,
}
DEFAULT_MASK = 15
BLOCKED_MASK = 48
MAX_METRES = 25


def linear_parts(g):
    if g.geom_type == "LineString":
        return [g] if g.length > 1e-7 else []
    if hasattr(g, "geoms"):
        return [line for part in g.geoms for line in linear_parts(part)]
    return []


def slice_geometry(g, start_fraction, end_fraction):
    """Proportional placement on the source's ordered route geometry."""
    length = g.length
    start = start_fraction * length
    end = end_fraction * length
    offset = 0
    parts = []
    for line in linear_parts(g):
        a = max(0, start - offset)
        b = min(line.length, end - offset)
        if b > a + 1e-8:
            parts.append(substring(line, a, b))
        offset += line.length
    return (
        parts[0]
        if len(parts) == 1
        else MultiLineString(parts) if parts else LineString()
    )


def make_sections(zones, exclusion_mask, max_metres=MAX_METRES):
    groups = defaultdict(list)
    invalid = []
    ratios = []
    sections = []
    stats = Counter()
    for i, z in enumerate(zones):
        a = z["measure_from"]
        b = z["measure_to"]
        g = z["geometry"]
        if (
            a is None
            or b is None
            or not math.isfinite(a + b)
            or abs(b - a) < 1e-7
            or g.length < 1e-7
        ):
            invalid.append(
                {
                    "zone_index": i,
                    "zone_id": z["zone_id"],
                    "reference_length_m": g.length,
                    "reason": "missing/equal route measures or empty geometry",
                }
            )
            continue
        if b < a:
            a, b = b, a
            g = shapely.reverse(g)
        ratios.append(g.length / (b - a))
        groups[z["key"]].append(dict(index=i, a=a, b=b, g=g, bit=BITS[z["category"]]))
    for key in sorted(groups, key=str):
        rows = groups[key]
        ends = sorted({v for r in rows for v in [r["a"], r["b"]]})
        for a, b in zip(ends, ends[1:]):
            if b - a < 1e-7:
                continue
            active = [r for r in rows if r["a"] <= a + 1e-8 and r["b"] >= b - 1e-8]
            if not active:
                continue
            chosen = min(
                active, key=lambda r: (r["b"] - r["a"], zones[r["index"]]["zone_id"])
            )
            bits = 0
            for r in active:
                bits |= r["bit"]
            g = slice_geometry(
                chosen["g"],
                (a - chosen["a"]) / (chosen["b"] - chosen["a"]),
                (b - chosen["a"]) / (chosen["b"] - chosen["a"]),
            )
            stats["route_intervals"] += 1
            if g.intersects(exclusion_mask):
                g = g.difference(exclusion_mask)
                stats["masked_intervals"] += 1
            for line in linear_parts(g):
                count = max(1, math.ceil(line.length / max_metres))
                for j in range(count):
                    part = substring(
                        line, j * line.length / count, (j + 1) * line.length / count
                    )
                    if part.length < 1e-7:
                        continue
                    sections.append(
                        {
                            "id": len(sections),
                            "geometry": part,
                            "length_m": part.length,
                            "mask": bits,
                            "zone_indices": sorted(r["index"] for r in active),
                            "key": key,
                            "route_interval": [a, b],
                        }
                    )
    stats.update(
        section_count=len(sections), face_groups=len(groups), invalid_zones=len(invalid)
    )
    return sections, dict(stats), invalid, ratios


def selected(mask, choices=DEFAULT_MASK, exclude_blocked=False):
    return bool(mask & choices) and not (exclude_blocked and mask & BLOCKED_MASK)
