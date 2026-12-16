from pathlib import Path
import json, gzip, csv, hashlib, gc
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("project")
parser.add_argument("--report")
args = parser.parse_args()
r = Path(args.project) / "parking"
api = r / "web/api/v1"
m = json.loads((api / "manifest.json").read_text())
for f in m["files"].values():
    p = api / f["path"]
    assert p.stat().st_size == f["bytes"]
    assert hashlib.sha256(p.read_bytes()).hexdigest() == f["sha256"]


def load(key):
    return json.load(gzip.open(api / m["files"][key]["path"], "rt"))


signs = load("prepared_signs")["features"]
assert len(signs) == 121256
index = {}
status = {}
nulls = 0
for f in signs:
    p = f["properties"]
    assert f["id"] == p["object_id"]
    assert p["object_id"] not in index
    if p["street_side_status"] == "resolved":
        assert (
            p["street_side"] in ["left", "right"]
            and p["street_side_basis"] == "matched_native_zone"
            and p["curb_zone_ids"]
        )
    else:
        assert p["street_side"] is None
    status[p["street_side_status"]] = status.get(p["street_side_status"], 0) + 1
    nulls += f["geometry"] is None
    index[p["object_id"]] = {
        k: p[k]
        for k in [
            "sign_id",
            "blockface_key",
            "route_id",
            "street_side",
            "street_side_status",
            "curb_zone_ids",
        ]
    }
assert status == m["summary"]["side_status_counts"]
assert nulls == 3
del signs
gc.collect()
zones = load("prepared_curb_zones")["features"]
zindex = {}
for f in zones:
    p = f["properties"]
    zindex[p["zone_id"]] = {
        k: p[k]
        for k in ["blockface_key", "route_id", "side", "matched_active_sign_ids"]
    }
assert len(zindex) == 75329
del zones
gc.collect()
relations = set()
with gzip.open(api / m["files"]["sign_zone_links"]["path"], "rt", newline="") as f:
    for row in csv.DictReader(f):
        s = index[row["sign_object_id"]]
        z = zindex[row["zone_id"]]
        assert row["zone_id"] in s["curb_zone_ids"]
        assert s["sign_id"] in z["matched_active_sign_ids"]
        assert (
            s["blockface_key"].strip().lower()
            == str(z["blockface_key"]).strip().lower()
        )
        assert s["route_id"].strip() == str(z["route_id"]).strip()
        assert row["street_side"] == s["street_side"] == z["side"].lower()
        key = (row["sign_object_id"], row["zone_id"])
        assert key not in relations
        relations.add(key)
assert len(relations) == 118540
source = r / "data/sign-classification-v1/classified_signs.csv.gz"
with (
    gzip.open(source, "rt", newline="") as a,
    gzip.open(api / m["files"]["prepared_signs_csv"]["path"], "rt", newline="") as b,
):
    original = csv.DictReader(a)
    prepared = csv.DictReader(b)
    count = 0
    for x, y in zip(original, prepared, strict=True):
        assert all(x[k] == y[k] for k in original.fieldnames)
        s = index[y["OBJECTID"]]
        assert y["prepared_street_side"] == (s["street_side"] or "")
        assert json.loads(y["prepared_curb_zone_ids"]) == s["curb_zone_ids"]
        count += 1
assert count == 121256
faces = load("prepared_block_faces")["records"]
assert len(faces) == 24830
for f in faces:
    for zid in f["curb_zone_ids"]:
        z = zindex[zid]
        assert (
            f["blockface_key"] == z["blockface_key"]
            and f["route_id"] == z["route_id"]
            and f["street_side"] == z["side"].lower()
        )
assert all(f["native_blockface_attribute_matches"] == 0 for f in faces)
del faces
gc.collect()
sections = load("modeled_sections")["features"]
assert len(sections) == 128086
for f in sections:
    p = f["properties"]
    assert 0 < p["modeled_length_m"] <= 25.000001
    for zid in p["covering_zone_ids"]:
        z = zindex[zid]
        assert (
            p["blockface_key"] == z["blockface_key"]
            and p["route_id"] == z["route_id"]
            and p["street_side"] == z["side"].lower()
        )
report = dict(
    verified_file_hashes=len(m["files"]),
    sign_records=count,
    side_status_counts=status,
    verified_sign_zone_links=len(relations),
    original_csv_fields_preserved=True,
    prepared_faces=24830,
    modeled_sections=128086,
    null_geometries_retained=3,
)
if args.report:
    Path(args.report).write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
