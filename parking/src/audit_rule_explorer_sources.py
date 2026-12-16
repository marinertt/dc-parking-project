from pathlib import Path
import json, gzip, hashlib, shutil
import argparse

parser = argparse.ArgumentParser(
    description="Audit frozen rule-explorer inputs and archive its source controls."
)
parser.add_argument("project")
parser.add_argument("report")
args = parser.parse_args()
r = Path(args.project) / "parking"
report = Path(args.report)
report.mkdir(parents=True, exist_ok=True)
for name in ["curb-rule-explorer-manifest.json", "curb-rule-explorer-audit.json"]:
    shutil.copyfile(r / "web" / name, report / name)
read = lambda p: json.loads(p.read_text())
baseline = r / "data/20261214-bridge-exclusions"
base_manifest = read(baseline / "manifest.json")
native_manifest = read(r / "data/signworks-native/manifest.json")
geo_manifest = read(r / "data/geographies-20261216/manifest.json")
sign_manifest = read(r / "data/sign-classification-v1/manifest.json")
sign_audit = read(r / "data/sign-classification-v1/audit.json")
baseline_summary = json.load(gzip.open(baseline / "results/parking.json.gz", "rt"))[
    "summary"
]
checks = []
sources = []


def check(path, expected, label):
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    checks.append(dict(source=label, sha256_matches=actual == expected))
    assert actual == expected, label


for src in base_manifest["sources"]:
    path = baseline / (src["layer"] + ".geojson")
    check(path, src["sha256"], "baseline " + src["layer"])
    sources.append(
        dict(
            dataset=src["layer"],
            api=src["source"],
            filter=src.get("predicate"),
            retrieved=src.get("retrieved"),
            role="Census / reporting / prior inventory and exclusions",
        )
    )
for src in native_manifest["sources"]:
    check(
        r / "data/signworks-native" / src["filename"],
        src["sha256"],
        "Signworks " + str(src["layer"]),
    )
    sources.append(
        dict(
            dataset="Signworks layer " + str(src["layer"]),
            api=src["url"],
            filter=src["where"],
            retrieved=src["count"],
            role="Sign schedule / zone extent / unresolved-reference audit",
        )
    )
for name, src in geo_manifest["files"].items():
    check(r / "data/geographies-20261216" / name, src["sha256"], name)
    sources.append(
        dict(
            dataset=name,
            api=src["url"],
            filter=src.get("query", {}).get(
                "where", "Published table / official boundary layer"
            ),
            retrieved=src.get("count"),
            role="Political boundaries / published SMD population",
        )
    )
check(
    r / "data/dc_active_parking_signs.zip",
    sign_manifest["input_zip_sha256"],
    "uploaded signs ZIP",
)
sources.append(
    dict(
        dataset="Uploaded active parking signs",
        api="https://maps2.dcgis.dc.gov/dcgis/rest/services/DDOT/Signworks/FeatureServer/1",
        filter="PARKINGZONETYPE=1 and SIGNSTATUS=1 (uploaded export)",
        retrieved=sign_audit["sign_records"],
        role="Original sign codes, groups, schedules, source joins",
    )
)
provenance = dict(
    sources=sources,
    hash_checks=checks,
    sign_audit=sign_audit,
    baseline_inventory_totals=baseline_summary["totals"],
    population_assignment_notes=read(r / "web/curb-rule-geographies.json")[
        "allocations"
    ],
    source_dates=dict(
        baseline=base_manifest.get("completed_at"),
        native_signworks=native_manifest.get("downloaded_at"),
        geographies=geo_manifest.get("downloaded_at"),
    ),
    important="Different source tables have different units. Counts of signs, zones, reference lines, sections, people, assets and spaces must not be added.",
)
(report / "input-provenance.json").write_text(json.dumps(provenance, indent=2))

audit = read(report / "curb-rule-explorer-audit.json")
raw_zones = json.load(
    gzip.open(
        r / "data/curb-parking-categories-v1/curb_parking_categories.geojson.gz", "rt"
    )
)["features"]
unsupported = []
for record in audit["invalid_zones"]:
    p = raw_zones[record["zone_index"]]["properties"]
    a = p["measure_from"]
    b = p["measure_to"]
    unsupported.append(
        dict(
            zone_id=p["zone_id"],
            source_code=p["source_code"],
            reference_geometry_length_m=record["reference_length_m"],
            measure_from=a,
            measure_to=b,
            raw_route_span=abs(b - a) if a is not None and b is not None else None,
            reason=record["reason"],
        )
    )
provenance["unsupported_zone_route_spans"] = unsupported
provenance["unsupported_extent_note"] = (
    "A nonzero raw route span on a zero-geometry record is not measured physical curb length. These records are omitted from the section model; an omitted restriction is not evidence that parking is permitted."
)
(report / "input-provenance.json").write_text(json.dumps(provenance, indent=2))
print(
    "Verified",
    len(checks),
    "input hashes and recorded",
    len(unsupported),
    "unsupported source records.",
)
