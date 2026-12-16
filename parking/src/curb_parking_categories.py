"""Four curb-rule categories; deliberately not a present-time permission engine."""

from collections import Counter
from pathlib import Path
import argparse, csv, gzip, hashlib, json

CATEGORIES = {
    "prohibited": {"label": "Parking prohibited", "color": "#bd283b"},
    "permitted_with_conditions": {
        "label": "Parking permitted with conditions",
        "color": "#23816d",
    },
    "reserved_special_use": {"label": "Reserved / special use", "color": "#7053a1"},
    "unknown": {"label": "Unknown", "color": "#85858c"},
}
PROHIBITED = {
    "no_parking",
    "no_standing",
    "no_stopping",
    "bike_lane",
    "street_sweeping",
    "snow_emergency",
    "emergency_restriction",
}
PERMITTED = {"paid_parking", "time_limited", "residential_permit"}
RESERVED = {
    "accessible",
    "government",
    "diplomatic",
    "reserved",
    "vehicle_specific",
    "loading",
    "pickup_dropoff",
    "bus_zone",
    "residents_only",
}


def classify_zone(zone):
    reasons = []
    rules = zone.get("normalized_rules", [])
    classes = set()
    # No nearest-sign or code-only fallback is sufficient for curb attachment.
    if (
        not zone.get("matched_active_sign_ids")
        or zone.get("unmatched_sign_tokens")
        or zone.get("ambiguous_sign_tokens")
    ):
        reasons.append("active_sign_attachment_incomplete")
    if any(
        f in zone.get("review_flags", [])
        for f in [
            "native_data_error",
            "source_sign_categories_disagree",
            "sign_code_absent_from_upload",
        ]
    ):
        reasons.append("source_rule_or_geometry_conflict")
    for rule in rules:
        category = rule.get("category")
        if rule.get("role") != "rule":
            reasons.append("modifier_or_instruction_without_complete_parent_policy")
            continue
        if category in PROHIBITED:
            classes.add("prohibited")
        elif category in PERMITTED:
            classes.add("permitted_with_conditions")
        elif category in RESERVED:
            classes.add("reserved_special_use")
        elif category == "special_event" and rule.get("cds_activity") == "no parking":
            classes.add("prohibited")
        elif category == "special_event" and rule.get("cds_activity") == "parking":
            classes.add("permitted_with_conditions")
        else:
            reasons.append("rule_does_not_resolve_parking_access")
        if "exception_details_require_review" in rule.get("review_flags", []):
            reasons.append("unresolved_exception")
    if str(zone.get("source_exception") or "").strip():
        reasons.append("source_exception_requires_evaluation")
    if len(classes) != 1:
        reasons.append("multiple_or_missing_access_categories")
    category = next(iter(classes)) if len(classes) == 1 and not reasons else "unknown"
    bands = zone.get("schedule", {}).get("bands", [])
    conditions = sorted({c for r in rules for c in r.get("conditions", [])})
    # Conditions such as DC no-standing semantics do not by themselves imply an event calendar.
    calendar_conditions = {
        "snow emergency",
        "street sweeping",
        "school days",
        "game days",
        "special events",
        "special_placard_exception",
    }
    if not bands or any(
        b.get("status") not in ["decoded", "explicit_anytime_text", "conditional"]
        for b in bands
    ):
        timing = "schedule_unresolved"
    elif calendar_conditions.intersection(conditions) or any(
        b.get("designated_period") for b in bands
    ):
        timing = "conditional_schedule"
    elif any(
        b.get("all_day")
        and set(b.get("days_of_week", []))
        == {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
        for b in bands
    ):
        timing = "all_week_as_recorded"
    else:
        timing = "scheduled_hours"
    return {
        "parking_category": category,
        "parking_category_label": CATEGORIES[category]["label"],
        "parking_category_color": CATEGORIES[category]["color"],
        "parking_timing": timing,
        "parking_category_reasons": sorted(set(reasons)),
        "parking_classification_scope": "individual_native_zone_rule_not_combined_curb_permission",
        "current_parking_permission": None,
        "permanently_unavailable": None,
    }


def map_category(zone):
    """Distinguish timing in the display without granting parking permission."""
    category = zone["parking_category"]
    if category != "prohibited":
        return category
    return {
        "all_week_as_recorded": "prohibited",
        "scheduled_hours": "scheduled_restriction",
        "conditional_schedule": "event_restriction",
        "schedule_unresolved": "unknown",
    }.get(zone.get("parking_timing"), "unknown")


def build(input_path, output):
    input_path = Path(input_path)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    data = json.loads(gzip.decompress(input_path.read_bytes()))
    counts = Counter()
    timing = Counter()
    cross = Counter()
    rows = []
    for feature in data["features"]:
        p = feature["properties"]
        result = classify_zone(p)
        p.update(result)
        counts[result["parking_category"]] += 1
        timing[result["parking_timing"]] += 1
        cross[(p.get("source_code", ""), result["parking_category"])] += 1
        rows.append(
            {
                k: p.get(k)
                for k in [
                    "zone_id",
                    "blockface_key",
                    "route_id",
                    "side",
                    "measure_from",
                    "measure_to",
                    "source_code",
                    "source_group",
                    "parking_category",
                    "parking_category_label",
                    "parking_timing",
                    "parking_category_reasons",
                    "schedule",
                    "source_exception",
                    "normalized_rules",
                    "review_flags",
                    "parking_classification_scope",
                    "current_parking_permission",
                    "permanently_unavailable",
                ]
            }
        )
    (output / "curb_parking_categories.geojson.gz").write_bytes(
        gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0)
    )
    with gzip.open(output / "curb_parking_categories.csv.gz", "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: (
                        json.dumps(v, separators=(",", ":"))
                        if isinstance(v, (list, dict))
                        else v
                    )
                    for k, v in row.items()
                }
            )
    audit = json.loads((input_path.parent / "audit.json").read_text())
    for source_name, target_name in [
        ("classified_segments.geojson.gz", "unknown_segmented_sections.geojson.gz"),
        ("unresolved_native_sections.geojson.gz", "unknown_nozone_sections.geojson.gz"),
    ]:
        sections = json.loads(
            gzip.decompress((input_path.parent / source_name).read_bytes())
        )
        for section in sections["features"]:
            section["properties"].update(
                parking_category="unknown",
                parking_category_label=CATEGORIES["unknown"]["label"],
                parking_category_color=CATEGORIES["unknown"]["color"],
                parking_timing="schedule_unresolved",
                current_parking_permission=None,
                permanently_unavailable=None,
                parking_category_reasons=["native_section_rules_unresolved"],
            )
        (output / target_name).write_bytes(
            gzip.compress(json.dumps(sections, separators=(",", ":")).encode(), mtime=0)
        )
    summary = {
        "version": "curb-parking-categories-v1",
        "source_zone_records": len(rows),
        "categories": [
            dict(id=k, **v, zone_records=counts[k]) for k, v in CATEGORIES.items()
        ],
        "timing_counts": dict(timing),
        "code_category_counts": [
            dict(code=k[0], category=k[1], zone_records=v)
            for k, v in sorted(cross.items())
        ],
        "scope": "Individual native parking-zone rules; overlapping rules have not been evaluated together.",
        "unknown_native_segment_records": audit["native_segment_records"],
        "unknown_nozone_records": audit["native_unresolved_sections"],
        "current_permission_evaluated": False,
        "parking_ratios_changed": False,
        "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
    }
    assert sum(counts.values()) == len(data["features"])
    (output / "summary.json").write_text(json.dumps(summary, indent=2))
    (output / "manifest.json").write_text(
        json.dumps(
            {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in output.iterdir()
                if p.is_file() and p.name != "manifest.json"
            },
            indent=2,
        )
    )
    print(json.dumps({"counts": dict(counts), "timing": dict(timing)}, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    args = parser.parse_args()
    build(args.input, args.output)
