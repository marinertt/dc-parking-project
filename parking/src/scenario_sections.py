"""Create disjoint, selectable curb sections from the pinned access-reviewed model."""

from pathlib import Path
import argparse, gzip, hashlib, json, tempfile
import numpy as np
import shapely
from shapely.geometry import mapping
from shapely.ops import substring
from pyproj import Transformer
from access import build
from lengths import CATEGORIES, GRID, linear


def write_sections(groups, clusters, output, snapshot_id, max_metres=25):
    inv = Transformer.from_crs(26985, 4326, always_xy=True)
    rows = []
    reconciliation = []
    for c in clusters:
        key = c["kpi"]["cluster_id"]
        assigned = shapely.LineString()
        # Match the model's evidence precedence; union removes coincident duplicates.
        for cat in ["needs_review", "paid_policy", "permit_zone", "inventory_only"]:
            parts = groups[key]["candidate"][cat]
            g = linear(
                shapely.difference(
                    shapely.union_all(parts, grid_size=GRID), assigned, grid_size=GRID
                )
            )
            assigned = linear(shapely.union_all([assigned, g], grid_size=GRID))
            lines = list(shapely.get_parts(g))
            lines.sort(key=lambda x: (*x.bounds, x.wkb_hex))
            for line in lines:
                if line.length < 1e-6:
                    continue
                count = int(np.ceil(line.length / max_metres))
                for j in range(count):
                    part = substring(
                        line, j * line.length / count, (j + 1) * line.length / count
                    )
                    coords = np.asarray(part.coords)
                    lon, lat = inv.transform(coords[:, 0], coords[:, 1])
                    xy = np.column_stack([lon, lat]).round(7).tolist()
                    rows.append([len(rows), key, cat, part.length, xy])
        total = sum(r[3] for r in rows if r[1] == key)
        delta = total - c["kpi"]["candidate_length_m"]
        if abs(delta) > max(0.5, c["kpi"]["candidate_length_m"] * 1e-5):
            raise ValueError("Section reconciliation mismatch " + key)
        reconciliation.append(
            dict(
                cluster_id=key,
                section_length_m=total,
                baseline_length_m=c["kpi"]["candidate_length_m"],
                residual_m=delta,
            )
        )
    result = dict(
        schema_version=1,
        snapshot_id=snapshot_id,
        max_section_metres=max_metres,
        columns=["id", "cluster_id", "evidence", "length_m", "coordinates"],
        sections=rows,
        reconciliation=reconciliation,
    )
    raw = gzip.compress(
        json.dumps(result, separators=(",", ":"), allow_nan=False).encode(), mtime=0
    )
    Path(output).write_bytes(raw)
    print("Sections:", len(rows), "compressed bytes:", len(raw))
    return result


def generate(snapshot, output):
    snapshot = Path(snapshot)
    manifest = json.loads((snapshot / "manifest.json").read_text())
    with tempfile.TemporaryDirectory() as directory:
        # Rebuild access from the original length release without mutating it.
        parent = snapshot.parent / manifest["parent_snapshot_id"]
        build(
            parent,
            Path(directory) / "sections-build",
            snapshot / "restricted-sites.geojson",
            snapshot / "access-registry.json",
            snapshot / "restricted-sites-metadata.json",
            snapshot / "restricted-sites-source.json",
            section_writer=lambda groups, clusters, inv: write_sections(
                groups, clusters, output, snapshot.name
            ),
            exclude_highways=manifest.get("road_eligibility")
            == "exclude-named-highways-v1",
            exclude_wharf=manifest.get("wharf_exclusions")
            in ("wharf-curb-v1", "wharf-curb-v2"),
            southwest_frontage=manifest.get("wharf_exclusions") == "wharf-curb-v2",
            bridge_data=(
                snapshot
                if manifest.get("bridge_exclusions") == "bridge-road-v1"
                else None
            ),
        )
    meta = dict(
        schema_version=1,
        snapshot_id=snapshot.name,
        payload="scenario-sections-v1.json.gz",
        sha256=hashlib.sha256(Path(output).read_bytes()).hexdigest(),
        access_files=manifest["access_files"],
        source_manifest_sha256=hashlib.sha256(
            (snapshot / "manifest.json").read_bytes()
        ).hexdigest(),
        max_section_metres=25,
    )
    Path(output).with_name("scenario-sections-v1.json").write_text(
        json.dumps(meta, indent=2)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("snapshot")
    p.add_argument("output")
    a = p.parse_args()
    generate(a.snapshot, a.output)
