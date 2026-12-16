"""Publish a short, stable entry point and direct prepared-data file URLs."""

from pathlib import Path
import argparse, hashlib, json, shutil

ALIASES = {
    "prepared_signs_csv": "signs.csv.gz",
    "prepared_signs": "signs.geojson.gz",
    "prepared_curb_zones": "curb-zones.geojson.gz",
    "prepared_block_faces": "street-faces.json.gz",
    "sign_zone_links": "sign-zone-links.csv.gz",
    "modeled_sections": "curb-sections.geojson.gz",
    "sign_code_crosswalk": "sign-code-crosswalk.csv",
    "original_sign_export": "original-sign-export.zip",
}


def export(project, site):
    project = Path(project)
    site = Path(site)
    api = project / "parking/web/api/v1"
    source = json.loads((api / "manifest.json").read_text())
    target = site / "parking/raw-labeled-curb-data"
    target.mkdir(parents=True, exist_ok=True)
    files = {}
    for key, name in ALIASES.items():
        item = source["files"][key]
        path = api / item["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Data export hash mismatch " + key)
        shutil.copyfile(path, target / name)
        files[key] = dict(item, path=name)
    manifest = dict(
        source,
        files=files,
        schema="schema.json",
        entry_point="/parking/raw-labeled-curb-data/",
        usage="Download a listed filename directly from this folder, or fetch this manifest to discover the current frozen release and SHA-256 checksums.",
    )
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2))
    shutil.copyfile(api / "schema.json", target / "schema.json")
    shutil.copyfile(
        project / "parking/templates/raw-labeled-curb-data.html", target / "index.html"
    )
    (target / "README.txt").write_text(
        "Prepared parking sign and curb data\n\nAll data files are direct static downloads. Gzip files contain CSV, JSON or GeoJSON.\nSign street_side is left/right relative to the native road route direction; not compass N/S/E/W.\nOriginal numeric SIDE and decoded sign arrows are separate fields. Unknowns remain flagged.\nCurrent sides resolve from exact matched native curb-zone references. The separate native\nblock-face attribute table uses a different key generation and is not forced into these joins.\nSource sign ANC/ward tags are original attributes. Model section allocations use map boundaries.\nPrepared source exports retain all records; only modeled sections have reviewed access masks applied.\nNo user what-if edits, occupancy or live parking permission are implied.\n\nSee manifest.json for release, counts, SHA-256 checksums, source fingerprints and format.\nSee schema.json for field meanings and limitations.\nOriginal uploaded CSVs are preserved in original-sign-export.zip.\n"
    )
    print(
        json.dumps(
            dict(
                path=str(target),
                release=source["release"],
                files=len(files),
                bytes=sum(f["bytes"] for f in files.values()),
            ),
            indent=2,
        )
    )
    return target


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("project")
    p.add_argument("site")
    a = p.parse_args()
    export(a.project, a.site)
