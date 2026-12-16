"""Export one reviewed parking snapshot to its sibling website directory."""

from pathlib import Path
import argparse, gzip, hashlib, json, shutil, zipfile


def export(snapshot, site_root):
    snapshot = Path(snapshot)
    site_root = Path(site_root)
    project = Path(__file__).resolve().parents[2]
    manifest = json.loads((snapshot / "manifest.json").read_text())
    sid = manifest["snapshot_id"]
    if sid != snapshot.name:
        raise ValueError("Snapshot directory/manifest mismatch")
    results = snapshot / "results"
    summary = json.loads((results / "verification.json").read_text())
    if summary["snapshot_id"] != sid:
        raise ValueError("Results snapshot mismatch")
    for source in manifest["sources"]:
        for filename, expected in [
            (source["layer"] + ".geojson", source["sha256"]),
            (source["layer"] + "-metadata.json", source["metadata_sha256"]),
        ]:
            if (
                hashlib.sha256((snapshot / filename).read_bytes()).hexdigest()
                != expected
            ):
                raise ValueError("Source hash mismatch: " + filename)
    for filename, expected in manifest.get("access_files", {}).items():
        if hashlib.sha256((snapshot / filename).read_bytes()).hexdigest() != expected:
            raise ValueError("Access source hash mismatch")
    destination = site_root / "dc-transit/parking"
    target = destination / "snapshots" / sid
    target.mkdir(parents=True, exist_ok=True)
    if (target / "manifest.json").exists() and (
        target / "manifest.json"
    ).read_bytes() != (snapshot / "manifest.json").read_bytes():
        raise ValueError("Immutable snapshot manifest changed; use a new snapshot ID")
    for name in [
        "parking.json.gz",
        "cluster_kpis.csv",
        "assignments.csv",
        "large_curb_counts.csv",
        "field_audit_sample.csv",
        "boundary_sensitivity.csv",
        "verification.json",
        "cluster_lengths.csv",
        "curb_lengths.csv",
        "cluster_access.csv",
        "curb_access.csv",
    ]:
        if (target / name).exists() and (target / name).read_bytes() != (
            results / name
        ).read_bytes():
            raise ValueError(
                "Immutable snapshot result changed; use a new snapshot ID: " + name
            )
    if (
        not (results / "cluster_lengths.csv").is_file()
        or not (results / "curb_lengths.csv").is_file()
    ):
        raise ValueError(
            "Build a curb-length release before publishing the current map"
        )
    with gzip.open(results / "parking.json.gz", "rt") as stream:
        payload = json.load(stream)
    if payload.get("schema_version") != 3:
        raise ValueError(
            "The current map requires an access-reviewed curb-length payload"
        )
    if manifest.get("road_eligibility") != "exclude-named-highways-v1":
        raise ValueError("Current map requires a highway-free release")
    if manifest.get("wharf_exclusions") != "wharf-curb-v2":
        raise ValueError("Current map requires the Wharf curb correction")
    if manifest.get("bridge_exclusions") != "bridge-road-v1":
        raise ValueError("Current map requires bridge and South Capitol exclusions")
    for name in ["scenario-sections-v1.json", "scenario-sections-v1.json.gz"]:
        source = results / name
        if not source.exists():
            raise ValueError("Build selectable scenario sections before publishing")
        if (target / name).exists() and (
            target / name
        ).read_bytes() != source.read_bytes():
            raise ValueError("Immutable scenario sections changed")
    scenario = json.loads((results / "scenario-sections-v1.json").read_text())
    if (
        scenario["access_files"] != manifest.get("access_files")
        or scenario["source_manifest_sha256"]
        != hashlib.sha256((snapshot / "manifest.json").read_bytes()).hexdigest()
    ):
        raise ValueError("Scenario input manifest mismatch")
    if (
        scenario["snapshot_id"] != sid
        or hashlib.sha256((results / scenario["payload"]).read_bytes()).hexdigest()
        != scenario["sha256"]
    ):
        raise ValueError("Scenario section source/hash mismatch")
    for name in ["scenario-sections-v1.json", "scenario-sections-v1.json.gz"]:
        shutil.copy2(results / name, target / name)
    for p in (project / "parking/web").iterdir():
        if p.is_dir():
            shutil.copytree(p, destination / p.name, dirs_exist_ok=True)
        else:
            shutil.copy2(p, destination / p.name)
    shutil.copy2(
        project / "transit/transit_connectivity/assets/leaflet.js",
        destination / "leaflet.js",
    )
    for name in [
        "parking.json.gz",
        "cluster_kpis.csv",
        "assignments.csv",
        "large_curb_counts.csv",
        "field_audit_sample.csv",
        "boundary_sensitivity.csv",
        "verification.json",
        "cluster_lengths.csv",
        "curb_lengths.csv",
        "cluster_access.csv",
        "curb_access.csv",
    ]:
        shutil.copy2(results / name, target / name)
    shutil.copy2(snapshot / "manifest.json", target / "manifest.json")
    for filename, expected in manifest.get("access_files", {}).items():
        if hashlib.sha256((snapshot / filename).read_bytes()).hexdigest() != expected:
            raise ValueError("Access source hash mismatch")
        shutil.copy2(snapshot / filename, target / filename)
    if (results / "highway_exclusions.csv").exists():
        if (target / "highway_exclusions.csv").exists() and (
            target / "highway_exclusions.csv"
        ).read_bytes() != (results / "highway_exclusions.csv").read_bytes():
            raise ValueError("Immutable highway exclusions changed")
        shutil.copy2(
            results / "highway_exclusions.csv", target / "highway_exclusions.csv"
        )
    if (results / "wharf_exclusions.csv").exists():
        if (target / "wharf_exclusions.csv").exists() and (
            target / "wharf_exclusions.csv"
        ).read_bytes() != (results / "wharf_exclusions.csv").read_bytes():
            raise ValueError("Immutable Wharf exclusions changed")
        shutil.copy2(results / "wharf_exclusions.csv", target / "wharf_exclusions.csv")
    for filename, expected in manifest["bridge_files"].items():
        if hashlib.sha256((snapshot / filename).read_bytes()).hexdigest() != expected:
            raise ValueError("Bridge input hash mismatch")
        if (target / filename).exists() and (target / filename).read_bytes() != (
            snapshot / filename
        ).read_bytes():
            raise ValueError("Immutable bridge inputs changed")
        shutil.copy2(snapshot / filename, target / filename)
    if (target / "bridge_exclusions.csv").exists() and (
        target / "bridge_exclusions.csv"
    ).read_bytes() != (results / "bridge_exclusions.csv").read_bytes():
        raise ValueError("Immutable bridge exclusions changed")
    shutil.copy2(results / "bridge_exclusions.csv", target / "bridge_exclusions.csv")
    # Fixed metadata makes identical source content produce an identical archive.
    with zipfile.ZipFile(
        target / "source-data.zip",
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for p in sorted(snapshot.iterdir()):
            if p.is_file():
                info = zipfile.ZipInfo(p.name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(
                    info,
                    p.read_bytes(),
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=9,
                )
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    directory = "snapshots/" + sid + "/"
    index = dict(
        snapshot_id=sid,
        directory=directory,
        payload=directory + "parking.json.gz",
        payload_sha256=digest(target / "parking.json.gz"),
        archive_sha256=digest(target / "source-data.zip"),
    )
    if (project / "parking/web/api/v1/manifest.json").exists():
        from export_short_data_path import export as export_data_shortcut

        export_data_shortcut(project, site_root)
    # Publish the version index only after all artifact copies and validations.
    (destination / "current.json").write_text(json.dumps(index, indent=2))
    print(json.dumps(index, indent=2))
    return index


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("snapshot", type=Path)
    p.add_argument("--site-root", type=Path, required=True)
    a = p.parse_args()
    export(a.snapshot, a.site_root)
