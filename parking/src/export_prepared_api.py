"""Export original and prepared parking records as a static, versioned data API."""

from pathlib import Path
from collections import defaultdict, Counter
from contextlib import contextmanager
import argparse, csv, gzip, hashlib, io, json, shutil

SCHEMA_VERSION = 1


def clean(value):
    return str(value or "").strip()


def normalized_guid(value):
    return clean(value).strip("{}").upper()


def side_value(value):
    value = clean(value).lower()
    return value if value in ["left", "right"] else None


def resolve_side(sign, face_rows, zone_rows):
    route = clean(sign.get("route_id"))
    face = clean(sign.get("blockface_key")).lower()
    flags = []
    valid_faces = [
        r
        for r in face_rows
        if clean(r.get("ROUTEID")) == route
        and clean(r.get("BLOCKFACEKEY")).lower() == face
    ]
    valid_zones = [
        r
        for r in zone_rows
        if clean(r.get("route_id")) == route
        and clean(r.get("blockface_key")).lower() == face
    ]
    if face_rows and not valid_faces:
        flags.append("native_blockface_route_scope_mismatch")
    if len(valid_zones) != len(zone_rows):
        flags.append("linked_zone_route_or_face_scope_mismatch")
    a = {side_value(r.get("SIDE")) for r in valid_faces}
    a.discard(None)
    b = {side_value(r.get("side")) for r in valid_zones}
    b.discard(None)
    candidates = a | b
    if len(candidates) > 1:
        status = "conflict"
        side = None
        basis = "conflicting_native_records"
        flags.append("native_route_side_conflict")
    elif len(candidates) == 1:
        status = "resolved"
        side = next(iter(candidates))
        basis = (
            "agreeing_blockface_and_zone"
            if a and b
            else "native_blockface" if a else "matched_native_zone"
        )
    else:
        status = "unknown"
        side = None
        basis = "unresolved"
        flags.append("native_route_side_unresolved")
    return dict(
        street_side=side,
        street_side_status=status,
        street_side_basis=basis,
        street_side_review_flags=flags,
        native_blockface_side_candidates=sorted(a),
        native_zone_side_candidates=sorted(b),
        curb_zone_ids=sorted({r["zone_id"] for r in valid_zones}),
    )


def read_gzip(path):
    return json.loads(gzip.decompress(Path(path).read_bytes()))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def gztext(path):
    with Path(path).open("wb") as raw:
        with gzip.GzipFile(
            filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=6
        ) as gz:
            with io.TextIOWrapper(gz, encoding="utf-8", newline="") as text:
                yield text


def geojson(path, features):
    count = 0
    with gztext(path) as stream:
        stream.write('{"type":"FeatureCollection","features":[')
        for f in features:
            if count:
                stream.write(",")
            stream.write(json.dumps(f, separators=(",", ":"), allow_nan=False))
            count += 1
        stream.write("]}")
    return count


def export(project, destination):
    project = Path(project)
    root = project / "parking"
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    classified = root / "data/sign-classification-v1"
    native = root / "data/signworks-native"
    curb = root / "data/curb-parking-categories-v1"
    class_manifest = json.loads((classified / "manifest.json").read_text())
    native_manifest = json.loads((native / "manifest.json").read_text())
    model_manifest = json.loads(
        (root / "web/curb-rule-explorer-manifest.json").read_text()
    )
    for name in ["classified_signs.json.gz", "classified_signs.csv.gz"]:
        if sha(classified / name) != class_manifest["files"][name]:
            raise ValueError("Classified input changed: " + name)
    for item in native_manifest["sources"]:
        if item["layer"] == 5 and sha(native / item["filename"]) != item["sha256"]:
            raise ValueError("Block-face input hash mismatch")
    if (
        sha(root / "data/dc_active_parking_signs.zip")
        != class_manifest["input_zip_sha256"]
    ):
        raise ValueError("Original uploaded ZIP hash mismatch")
    if sha(root / "web" / model_manifest["payload"]) != model_manifest["sha256"]:
        raise ValueError("Model payload hash mismatch")
    curb_manifest = json.loads((curb / "manifest.json").read_text())
    if (
        sha(curb / "curb_parking_categories.geojson.gz")
        != curb_manifest["curb_parking_categories.geojson.gz"]
    ):
        raise ValueError("Prepared zone input hash mismatch")
    code_hash = sha(Path(__file__))
    identity = hashlib.sha256(
        (
            sha(classified / "manifest.json")
            + sha(native / "manifest.json")
            + sha(curb / "manifest.json")
            + model_manifest["sha256"]
            + code_hash
        ).encode()
    ).hexdigest()[:12]
    release = "prepared-20261216-" + identity
    target = destination / "datasets" / release
    target.mkdir(parents=True, exist_ok=True)
    signs = read_gzip(classified / "classified_signs.json.gz")["records"]
    faces = read_gzip(native / "layer-5.json.gz")["records"]
    zones = read_gzip(curb / "curb_parking_categories.geojson.gz")["features"]
    byface = defaultdict(list)
    by_sign = defaultdict(list)
    relations = []
    for f in faces:
        byface[clean(f["BLOCKFACEKEY"]).lower()].append(f)
    for feature in zones:
        z = feature["properties"]
        for sid in z.get("matched_active_sign_ids", []):
            by_sign[normalized_guid(sid)].append(z)
    resolved = {}
    status_counts = Counter()
    basis_counts = Counter()
    relation_scope_omissions = 0
    for sign in signs:
        result = resolve_side(
            sign,
            byface.get(clean(sign["blockface_key"]).lower(), []),
            by_sign.get(normalized_guid(sign["sign_id"]), []),
        )
        resolved[sign["object_id"]] = result
        status_counts[result["street_side_status"]] += 1
        basis_counts[result["street_side_basis"]] += 1
        valid_ids = set(result["curb_zone_ids"])
        for zone in by_sign.get(normalized_guid(sign["sign_id"]), []):
            if zone["zone_id"] not in valid_ids:
                relation_scope_omissions += 1
                continue
            relations.append(
                dict(
                    sign_object_id=sign["object_id"],
                    sign_id=sign["sign_id"],
                    zone_id=zone["zone_id"],
                    blockface_key=zone["blockface_key"],
                    route_id=zone["route_id"],
                    street_side=side_value(zone["side"]),
                )
            )
    files = {}

    def describe(key, name, count, format, description):
        files[key] = dict(
            path="datasets/" + release + "/" + name,
            records=count,
            format=format,
            bytes=(target / name).stat().st_size,
            sha256=sha(target / name),
            description=description,
        )

    def sign_features():
        for s in signs:
            props = dict(s, **resolved[s["object_id"]])
            coords = props.pop("coordinates", None)
            yield dict(
                type="Feature",
                id=s["object_id"],
                geometry=dict(type="Point", coordinates=coords) if coords else None,
                properties=props,
            )

    count = geojson(target / "prepared-signs.geojson.gz", sign_features())
    assert count == 121256
    describe(
        "prepared_signs",
        "prepared-signs.geojson.gz",
        count,
        "GeoJSON+gzip",
        "Prepared sign points, decoded schedules/arrows, native street-side resolution, source IDs and linked curb zones.",
    )
    print("Exported prepared sign points", count, dict(status_counts), flush=True)
    extras = [
        "prepared_street_side",
        "prepared_street_side_status",
        "prepared_street_side_basis",
        "prepared_street_side_review_flags",
        "prepared_blockface_side_candidates",
        "prepared_zone_side_candidates",
        "prepared_curb_zone_ids",
    ]
    count = 0
    with (
        gzip.open(
            classified / "classified_signs.csv.gz", "rt", encoding="utf-8", newline=""
        ) as source,
        gztext(target / "prepared-signs.csv.gz") as out,
    ):
        reader = csv.DictReader(source)
        fields = reader.fieldnames
        writer = csv.DictWriter(out, fieldnames=fields + extras)
        writer.writeheader()
        for row in reader:
            r = resolved[row["OBJECTID"]]
            values = [
                r[k]
                for k in [
                    "street_side",
                    "street_side_status",
                    "street_side_basis",
                    "street_side_review_flags",
                    "native_blockface_side_candidates",
                    "native_zone_side_candidates",
                    "curb_zone_ids",
                ]
            ]
            writer.writerow(
                dict(
                    row,
                    **{
                        k: (
                            json.dumps(v, separators=(",", ":"))
                            if isinstance(v, list)
                            else v
                        )
                        for k, v in zip(extras, values)
                    },
                )
            )
            count += 1
    assert count == len(signs)
    describe(
        "prepared_signs_csv",
        "prepared-signs.csv.gz",
        count,
        "CSV+gzip",
        "Every original and previously classified CSV field, plus explicitly named prepared side/link columns.",
    )
    with gztext(target / "sign-zone-links.csv.gz") as out:
        writer = csv.DictWriter(
            out,
            fieldnames=[
                "sign_object_id",
                "sign_id",
                "zone_id",
                "blockface_key",
                "route_id",
                "street_side",
            ],
        )
        writer.writeheader()
        writer.writerows(
            sorted(relations, key=lambda r: (r["sign_object_id"], r["zone_id"]))
        )
    describe(
        "sign_zone_links",
        "sign-zone-links.csv.gz",
        len(relations),
        "CSV+gzip",
        "Exact native sign-to-zone joins, constrained by block-face and route IDs; no nearest-point assignments.",
    )
    shutil.copyfile(
        curb / "curb_parking_categories.geojson.gz",
        target / "prepared-curb-zones.geojson.gz",
    )
    describe(
        "prepared_curb_zones",
        "prepared-curb-zones.geojson.gz",
        len(zones),
        "GeoJSON+gzip",
        "Native curb-zone geometry, side/route measures, matched/unmatched sign references, rules, schedules, categories and review flags.",
    )
    grouped_faces = defaultdict(list)
    for f in zones:
        z = f["properties"]
        grouped_faces[(z["blockface_key"], z["route_id"], z["side"])].append(z)
    current_faces = []
    for (key, route, side), items in sorted(
        grouped_faces.items(), key=lambda p: str(p[0])
    ):
        current_faces.append(
            dict(
                blockface_key=key,
                route_id=route,
                street_side=side_value(side),
                curb_zone_ids=sorted(z["zone_id"] for z in items),
                matched_sign_ids=sorted(
                    {sid for z in items for sid in z["matched_active_sign_ids"]}
                ),
                zone_count=len(items),
                native_blockface_attribute_matches=sum(
                    clean(f.get("ROUTEID")) == clean(route)
                    for f in byface.get(clean(key).lower(), [])
                ),
            )
        )
    with gztext(target / "prepared-block-faces.json.gz") as out:
        out.write(
            json.dumps(
                {"records": current_faces}, separators=(",", ":"), allow_nan=False
            )
        )
    describe(
        "prepared_block_faces",
        "prepared-block-faces.json.gz",
        len(current_faces),
        "JSON+gzip",
        "Current street-face keys grouped from prepared curb zones, with route side, zone IDs and sign IDs. Geometry remains on individual curb-zone records; no geometric/length union is implied.",
    )
    shutil.copyfile(native / "layer-5.json.gz", target / "native-blockfaces.json.gz")
    describe(
        "native_blockfaces",
        "native-blockfaces.json.gz",
        len(faces),
        "JSON+gzip",
        "Native block-face attributes: keys, route ID, Left/Right, and measures. This cached table has no geometry and may be from a different key generation. Check native_blockface_attribute_matches on prepared faces; do not force a join.",
    )
    model = read_gzip(root / "web" / model_manifest["payload"])
    assert len(model["zones"]) == len(zones)
    for a, b in zip(model["zones"], zones):
        assert a["zone_id"] == b["properties"]["zone_id"]

    def section_features():
        for s in model["sections"]:
            refs = [zones[i]["properties"] for i in s[5]]
            keys = {(r["blockface_key"], r["route_id"], r["side"]) for r in refs}
            if len(keys) != 1:
                raise ValueError("Section combines incompatible street faces")
            face, route, side = next(iter(keys))
            alloc = {
                kind: [
                    dict(
                        area_id=model["geographies"][kind][i]["properties"][
                            "cluster_id"
                        ],
                        area_name=model["geographies"][kind][i]["properties"][
                            "cluster"
                        ],
                        length_m=m,
                    )
                    for i, m in rows
                ]
                for kind, rows in s[4].items()
            }
            yield dict(
                type="Feature",
                id=s[0],
                geometry=dict(type="LineString", coordinates=s[3]),
                properties=dict(
                    section_id=s[0],
                    modeled_length_m=s[1],
                    category_mask=s[2],
                    categories=[
                        c["id"] for c in model["categories"] if c["bit"] & s[2]
                    ],
                    blockface_key=face,
                    route_id=route,
                    street_side=side,
                    covering_zone_ids=[r["zone_id"] for r in refs],
                    geographic_allocations=alloc,
                ),
            )

    count = geojson(target / "modeled-curb-sections.geojson.gz", section_features())
    assert count == model_manifest["section_count"]
    describe(
        "modeled_sections",
        "modeled-curb-sections.geojson.gz",
        count,
        "GeoJSON+gzip",
        "Baseline shared model sections used by the map, with category memberships and apportioned geographic lengths. Reviewed exclusions have already been applied; user scenarios are not included.",
    )
    for key, name, source in [
        (
            "unresolved_segmented",
            "unresolved-segmented-sections.geojson.gz",
            classified / "classified_segments.geojson.gz",
        ),
        (
            "nozone_sections",
            "nozone-sections.geojson.gz",
            classified / "unresolved_native_sections.geojson.gz",
        ),
    ]:
        n = len(read_gzip(source)["features"])
        shutil.copyfile(source, target / name)
        describe(
            key,
            name,
            n,
            "GeoJSON+gzip",
            "Unresolved native source sections, exported separately; not inferred as parking permission or included in model lengths.",
        )
    shutil.copyfile(
        root / "data/dc_active_parking_signs.zip", target / "original-sign-export.zip"
    )
    describe(
        "original_sign_export",
        "original-sign-export.zip",
        121256,
        "ZIP",
        "Original uploaded citywide/ANC6D CSV exports and their README, unchanged.",
    )
    shutil.copyfile(
        classified / "sign_code_crosswalk.csv", target / "sign-code-crosswalk.csv"
    )
    describe(
        "sign_code_crosswalk",
        "sign-code-crosswalk.csv",
        226,
        "CSV",
        "Auditable sign-template to normalized-category translation.",
    )
    summary = dict(
        signs=len(signs),
        zones=len(zones),
        modeled_sections=count,
        blockface_records=len(faces),
        side_status_counts=dict(status_counts),
        side_basis_counts=dict(basis_counts),
        sign_zone_link_rows=len(relations),
        scope_conflicting_links_omitted=relation_scope_omissions,
        null_sign_geometries=sum(s["coordinates"] is None for s in signs),
        prepared_face_groups=len(current_faces),
        prepared_faces_with_native_attribute_match=sum(
            f["native_blockface_attribute_matches"] > 0 for f in current_faces
        ),
    )
    schema = dict(
        schema_version=1,
        coordinate_reference_system="EPSG:4326 (longitude, latitude)",
        length_crs="EPSG:26985 (metres)",
        street_side=dict(
            type="left | right | null",
            meaning="Relative to the native road route direction, not cardinal north/south/east/west. Original SIDE codes and sign-face arrows remain separate.",
            resolution="Match native BLOCKFACEKEY and ROUTEID. Read Side on native block-face records; corroborate against exact matched parking zones. If valid native sources disagree, leave side null and mark conflict. Never infer from undocumented numeric codes, arrow direction or nearest-point geometry.",
        ),
        fields={
            "object_id": "Original uploaded sign OBJECTID; primary sign-record key.",
            "sign_id": "Normalized native sign GUID, retained for source joins.",
            "side_raw": "Original numeric source SIDE value, preserved without invented decoding.",
            "street_side_status": "resolved / unknown / conflict",
            "street_side_basis": "agreeing_blockface_and_zone / native_blockface / matched_native_zone / unresolved / conflicting_native_records",
            "street_side_review_flags": "Side-specific issues, separate from overall source schedule/classification flags.",
            "curb_zone_ids": "Exact matched native zone IDs within the same block-face/route scope.",
            "schedule": "Decoded native days/hours, raw codes and uncertainty flags.",
            "modeled_length_m": "Projected model length; not geodesic measurement of displayed rounded coordinates or confirmed usable parking.",
            "geographic_allocations": "Length apportioned to each reporting area; views are alternatives, not additive.",
        },
        csv_notes="Original field names/values are unchanged. Added columns start with prepared_. Array values use JSON inside CSV cells.",
        limits=[
            "These are prepared source/model records, not aggregate neighborhood totals.",
            "Full sign/zone/native exports include restricted sites and zones outside the modeled map. Only modeled sections have the map exclusion masks applied.",
            "Unresolved segmented/NoZone exports remain separate. Missing source records are not unrestricted parking.",
            "Decoded schedules/categories and resolved native side do not certify current parking permission.",
            "No compass-side assignment is claimed; left/right is tied to the road route direction.",
            "The cached native block-face attribute table uses a different key generation in this snapshot; current sign sides are resolved from exactly matched native parking zones. Prepared street-face records provide the usable current links.",
        ],
    )
    manifest = dict(
        schema_version=1,
        release=release,
        files=files,
        summary=summary,
        schema="schema.json",
        provenance=dict(
            original_sign_zip_sha256=class_manifest["input_zip_sha256"],
            classified_manifest_sha256=sha(classified / "manifest.json"),
            native_manifest_sha256=sha(native / "manifest.json"),
            curb_category_manifest_sha256=sha(curb / "manifest.json"),
            model_payload_sha256=model_manifest["sha256"],
            exporter_sha256=code_hash,
        ),
        usage="Static read-only data API. Fetch this manifest, resolve each relative path, download, and decompress gzip if the body still starts with gzip magic bytes.",
    )
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (destination / "schema.json").write_text(json.dumps(schema, indent=2))
    (destination / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)
    return manifest


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("project")
    p.add_argument("destination")
    a = p.parse_args()
    export(a.project, a.destination)
