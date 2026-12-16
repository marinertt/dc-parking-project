"""Apply a CDS-aligned translation to uploaded signs and native DDOT curb policies."""

from pathlib import Path
from collections import defaultdict, Counter
import argparse, csv, gzip, hashlib, io, json, zipfile, math
from sign_rules import VERSION, CATEGORIES, Domains, classify_row, template, clean, guid


def dump(path, value):
    raw = json.dumps(value, separators=(",", ":"), allow_nan=False).encode()
    (
        path.write_bytes(gzip.compress(raw, mtime=0))
        if path.suffix == ".gz"
        else path.write_bytes(raw)
    )


def table(path, rows, fields=None):
    if not fields:
        fields = list(rows[0]) if rows else []
    target = (
        gzip.open(path, "wt", encoding="utf-8", newline="")
        if path.suffix == ".gz"
        else path.open("w", encoding="utf-8", newline="")
    )
    with target as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: (
                        json.dumps(v, separators=(",", ":"))
                        if isinstance(v, (dict, list))
                        else v
                    )
                    for k, v in row.items()
                }
            )


def load_native(folder, layer):
    return json.loads(
        gzip.decompress((folder / ("layer-" + str(layer) + ".json.gz")).read_bytes())
    )


def build(upload, native, output, metadata):
    upload = Path(upload)
    native = Path(native)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    domains = Domains(json.loads(Path(metadata).read_text()))
    native_manifest = json.loads((native / "manifest.json").read_text())
    for source in native_manifest["sources"]:
        assert (
            hashlib.sha256((native / source["filename"]).read_bytes()).hexdigest()
            == source["sha256"]
        )
    with zipfile.ZipFile(upload) as archive:
        raw = archive.read("dc_active_parking_signs.csv")
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        original_fields = reader.fieldnames
        rows = list(reader)
        anc = archive.read("anc6d_active_parking_signs.csv")
        anc_rows = list(
            csv.DictReader(io.StringIO(anc.decode("utf-8-sig"), newline=""))
        )
        readme = archive.read("README.txt").decode("utf-8-sig")
    assert len({r["OBJECTID"] for r in rows}) == len(rows)
    source_by_id = {r["OBJECTID"]: r for r in rows}
    assert all(source_by_id[r["OBJECTID"]] == r for r in anc_rows)
    timebands = defaultdict(list)
    for band in load_native(native, 2)["records"]:
        timebands[guid(band.get("SIGNID"))].append(band)
    face_records = load_native(native, 5)["records"]
    faces = defaultdict(list)
    for face in face_records:
        faces[clean(face.get("BLOCKFACEKEY"))].append(face)
    normalized = []
    enriched = []
    prefixes = defaultdict(list)
    sign_counts = Counter()
    review_counts = Counter()
    template_counts = Counter()
    corrected = Counter()
    bad_coordinates = 0
    for row in rows:
        rule = classify_row(row, domains, timebands.get(guid(row["SIGNID"])))
        try:
            lon, lat = float(row["_longitude"]), float(row["_latitude"])
            valid = (
                -77.13 <= lon <= -76.90
                and 38.79 <= lat <= 39.01
                and math.isfinite(lon + lat)
            )
        except (ValueError, TypeError):
            valid = False
            lon = lat = None
        if not valid:
            bad_coordinates += 1
            rule["review_flags"].append("coordinates_outside_dc_or_missing")
            rule["needs_review"] = True
        record = dict(
            object_id=row["OBJECTID"],
            sign_id=guid(row["SIGNID"]),
            support_id=guid(row["SUPPORTID"]),
            code=row["SIGNCODE"],
            description=row["SignDescription"],
            text=row["SIGNTEXT"],
            source_group=row["PARKINGGROUP"],
            blockface_key=row["BLOCKFACEKEY"],
            subblock_key=row["SUBBLOCKKEY"],
            route_id=row["ROUTEID"],
            side_raw=row["SIDE"],
            measure=row["MEASURE"],
            arrow_raw=row["SIGNARROWDIRECTION"],
            anc=row["ANC_ID"],
            ward=row["Ward_ID"],
            coordinates=[lon, lat] if valid else None,
            **rule,
        )
        normalized.append(record)
        prefixes[record["sign_id"].split("-")[0]].append(record)
        sign_counts[rule["category"]] += 1
        review_counts.update(rule["review_flags"])
        template_counts[
            (row["SIGNCODE"], row["SignDescription"], row["PARKINGGROUP"])
        ] += 1
        if row["PARKINGGROUP"] == "ERROR":
            corrected[rule["category"]] += 1
        enriched.append(
            dict(
                row,
                normalized_category=rule["category"],
                display_color=rule["color"],
                cds_activity=rule["cds_activity"],
                local_rule_type=rule["local_rule_type"],
                rule_role=rule["role"],
                user_classes=rule["user_classes"],
                conditions=rule["conditions"],
                max_stay_minutes=rule["max_stay_minutes"],
                decoded_arrow=rule["arrow"],
                decoded_schedule=rule["schedule"],
                needs_review=rule["needs_review"],
                review_flags=rule["review_flags"],
                evaluated_parking_permission="not_evaluated",
            )
        )
    additions = list(enriched[0])[len(original_fields) :]
    table(output / "classified_signs.csv.gz", enriched, original_fields + additions)
    anc_ids = {a["OBJECTID"] for a in anc_rows}
    table(
        output / "classified_anc6d_signs.csv",
        [r for r in enriched if r["OBJECTID"] in anc_ids],
    )
    registry = []
    templates_by_code = defaultdict(list)
    for (code, desc, group), count in sorted(template_counts.items()):
        rule = template(code, desc, group)
        registry.append(
            dict(code=code, description=desc, source_group=group, count=count, **rule)
        )
        templates_by_code[code.casefold()].append(rule)
    table(output / "sign_code_crosswalk.csv", registry)
    dump(output / "classified_signs.json.gz", dict(version=VERSION, records=normalized))
    zones = load_native(native, 3)["features"]
    zone_records = []
    zone_ids = defaultdict(list)
    zone_join = Counter()
    zones_category_counts = Counter()
    for feature in zones:
        z = feature["properties"]
        refs = [
            v.strip().upper() for v in clean(z.get("SIGNS")).split(",") if v.strip()
        ]
        matched = []
        missing = []
        ambiguous = []
        for ref in refs:
            candidates = prefixes.get(ref, [])
            candidates = [
                r
                for r in candidates
                if r["blockface_key"] == clean(z.get("BLOCKFACEKEY"))
                and r["code"].casefold() == clean(z.get("SIGNCODE")).casefold()
            ]
            if len(candidates) == 1:
                matched.append(candidates[0])
            elif candidates:
                ambiguous.append(ref)
            else:
                missing.append(ref)
        templates = templates_by_code.get(clean(z.get("SIGNCODE")).casefold(), [])
        categories = sorted(
            {r["category"] for r in matched}
            or {r["category"] for r in templates}
            or {"unresolved"}
        )
        flags = []
        if missing:
            flags.append("active_sign_reference_unmatched")
        if ambiguous:
            flags.append("short_sign_id_ambiguous")
        if not refs:
            flags.append("source_sign_reference_missing")
        if len(categories) > 1:
            flags.append("source_sign_categories_disagree")
        if not templates:
            flags.append("sign_code_absent_from_upload")
        errors = clean(z.get("DATA_ERRORS"))
        meaningful_errors = errors.replace("Missing:", "").replace("|", "").strip()
        if meaningful_errors:
            flags.append("native_data_error")
        band = domains.band(
            z.get("STARTDAY"), z.get("ENDDAY"), z.get("STARTTIME"), z.get("ENDTIME")
        )
        flags += band.get("flags", [])
        rules = [
            dict(
                {
                    k: r[k]
                    for k in [
                        "category",
                        "cds_activity",
                        "local_rule_type",
                        "role",
                        "user_classes",
                        "conditions",
                        "max_stay_minutes",
                    ]
                },
                review_flags=r.get("review_flags", r.get("template_flags", [])),
            )
            for r in (matched or templates)
        ]
        if any(r["review_flags"] for r in rules):
            flags.append("underlying_sign_rule_requires_review")
        record = dict(
            normalized_rules=rules,
            object_id=z["OBJECTID"],
            zone_id=z["ZONEID"],
            blockface_key=z["BLOCKFACEKEY"],
            route_id=z["ROUTEID"],
            side=z["SIDE"],
            measure_from=z["MEAS_FROM"],
            measure_to=z["MEAS_TO"],
            offset=z["OFFSET"],
            source_code=z["SIGNCODE"],
            source_group=z["PARKINGGROUP"],
            source_sign_tokens=refs,
            matched_active_sign_ids=sorted({r["sign_id"] for r in matched}),
            unmatched_sign_tokens=missing,
            ambiguous_sign_tokens=ambiguous,
            categories=categories,
            colors=[CATEGORIES[c]["color"] for c in categories],
            schedule=dict(time_zone="America/New_York", bands=[band]),
            source_exception=z.get("EXCEPTION"),
            source_data_errors=errors,
            review_flags=sorted(set(flags)),
            needs_review=bool(flags),
            evaluated_parking_permission=None,
        )
        zone_records.append(record)
        zone_ids[z["ZONEID"]].append(record)
        zones_category_counts.update(categories)
        zone_join[
            (
                "fully_matched"
                if refs and not missing and not ambiguous
                else "partial_or_unmatched"
            )
        ] += 1
        feature["properties"] = record
    dump(
        output / "classified_zones.geojson.gz",
        dict(type="FeatureCollection", features=zones),
    )
    table(output / "classified_zones.csv.gz", zone_records)
    segments = load_native(native, 4)["features"]
    segment_records = []
    segment_class = Counter()
    side_conflicts = 0
    for feature in segments:
        s = feature["properties"]
        refs = [v.strip() for v in clean(s.get("ZONES")).split(",") if v.strip()]
        policies = [z for ref in refs for z in zone_ids.get(ref, [])]
        missing = [ref for ref in refs if not zone_ids.get(ref)]
        categories = sorted(
            {c for z in policies for c in z["categories"]} or {"unresolved"}
        )
        flags = []
        if missing:
            flags.append("native_zone_reference_missing")
        if not refs:
            flags.append("native_zone_references_absent")
        if any(len(zone_ids.get(ref, [])) > 1 for ref in refs):
            flags.append("native_zone_id_duplicate")
        if any(
            z["blockface_key"] != s["BLOCKFACEKEY"]
            or str(z["route_id"]) != str(s["ROUTEID"])
            for z in policies
        ):
            flags.append("native_zone_scope_mismatch")
        if any(z["needs_review"] for z in policies):
            flags.append("referenced_policy_needs_review")
        if clean(s.get("LOC_ERROR")).upper() not in ["", "NO ERROR"]:
            flags.append("native_location_error")
        side_values = {
            clean(f.get("SIDE")).lower()
            for f in faces.get(clean(s.get("BLOCKFACEKEY")), [])
            if clean(f.get("SIDE"))
        }
        side = next(iter(side_values)) if len(side_values) == 1 else None
        if side is None:
            flags.append("blockface_side_unresolved")
        if side and any(clean(z["side"]).lower() != side for z in policies):
            flags.append("native_side_mismatch")
            side_conflicts += 1
        classification = "multiple_rules" if len(categories) > 1 else categories[0]
        record = dict(
            normalized_policies=policies,
            object_id=s["OBJECTID"],
            group_id=s["GROUPID"],
            blockface_key=s["BLOCKFACEKEY"],
            route_id=s["ROUTEID"],
            side=side,
            side_raw=s["SIDE"],
            from_support=s["FROMSUPPORT"],
            to_support=s["TOSUPPORT"],
            measure_from=s["MEAS_FROM"],
            measure_to=s["MEAS_TO"],
            offset=s["OFFSET"],
            zone_ids=refs,
            missing_zone_ids=missing,
            classification=classification,
            categories=categories,
            colors=[CATEGORIES[c]["color"] for c in categories],
            display_pattern="striped" if len(categories) > 1 else "solid",
            review_flags=sorted(set(flags)),
            needs_review=bool(flags),
            evaluated_parking_permission=None,
        )
        segment_records.append(record)
        segment_class[classification] += 1
        feature["properties"] = record
    dump(
        output / "classified_segments.geojson.gz",
        dict(type="FeatureCollection", features=segments),
    )
    table(output / "classified_segments.csv", segment_records)
    unknown = load_native(native, 10)["features"]
    for feature in unknown:
        feature["properties"].update(
            normalized_category="unresolved",
            display_color=CATEGORIES["unresolved"]["color"],
            reason="No derived zone is not evidence of unrestricted parking",
            evaluated_parking_permission=None,
        )
    dump(
        output / "unresolved_native_sections.geojson.gz",
        dict(type="FeatureCollection", features=unknown),
    )
    categories = [
        dict(
            v,
            sign_records=sign_counts[k],
            zone_records=zones_category_counts[k],
            segment_memberships=sum(k in s["categories"] for s in segment_records),
        )
        for k, v in CATEGORIES.items()
    ]
    audit = dict(
        version=VERSION,
        standard="Open Mobility Foundation Curb Data Specification",
        standard_release="1.1.0",
        standard_url="https://github.com/openmobilityfoundation/curb-data-specification/tree/1.1.0/curbs",
        status="CDS-aligned translation, not a complete validated CDS API feed",
        sign_records=len(rows),
        anc6d_records=len(anc_rows),
        sign_codes=len(registry),
        source_groups=dict(Counter(r["PARKINGGROUP"] for r in rows)),
        category_counts=dict(sign_counts),
        source_error_reclassified=dict(corrected),
        review_flag_counts=dict(review_counts),
        records_needing_review=sum(r["needs_review"] for r in normalized),
        invalid_coordinates=bad_coordinates,
        short_sign_prefix_collisions=sum(len(v) > 1 for v in prefixes.values()),
        native_zone_records=len(zone_records),
        native_zone_join_counts=dict(zone_join),
        duplicate_native_zone_ids=sum(len(v) > 1 for v in zone_ids.values()),
        native_segment_records=len(segment_records),
        segment_classifications=dict(segment_class),
        native_side_conflicts=side_conflicts,
        native_blockface_records=len(face_records),
        native_unresolved_sections=len(unknown),
        related_timeband_rows=sum(len(v) for v in timebands.values()),
        related_hourlimit_populated=sum(
            b.get("HOURLIMIT") is not None for v in timebands.values() for b in v
        ),
        parking_permission_evaluated=False,
        curb_supply_ratios_changed=False,
    )
    (output / "audit.json").write_text(json.dumps(audit, indent=2))
    (output / "categories.json").write_text(
        json.dumps(dict(version=VERSION, categories=categories), indent=2)
    )
    # Source byte hashes and exact original-field preservation are independently checked.
    with gzip.open(
        output / "classified_signs.csv.gz", "rt", encoding="utf-8", newline=""
    ) as stream:
        saved = csv.DictReader(stream)
        for original, processed in zip(rows, saved, strict=True):
            assert all(original[k] == processed[k] for k in original_fields)
    assert sum(sign_counts.values()) == len(rows)
    manifest = dict(
        version=VERSION,
        input_zip_sha256=hashlib.sha256(upload.read_bytes()).hexdigest(),
        input_city_csv_sha256=hashlib.sha256(raw).hexdigest(),
        input_anc_csv_sha256=hashlib.sha256(anc).hexdigest(),
        native_sources=native_manifest,
        sign_metadata_sha256=hashlib.sha256(Path(metadata).read_bytes()).hexdigest(),
        files={
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(output.iterdir())
            if f.is_file() and f.name != "manifest.json"
        },
    )
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(audit, indent=2))
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("upload")
    parser.add_argument("native")
    parser.add_argument("output")
    parser.add_argument("--metadata", required=True)
    a = parser.parse_args()
    build(a.upload, a.native, a.output, a.metadata)
