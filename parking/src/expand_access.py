"""Extend installation review with evidence-backed, source-record-specific exclusions."""

from pathlib import Path
import argparse, json, hashlib
import numpy as np
import shapely
from shapely.geometry import shape, mapping
from pyproj import Transformer


def build(parent, destination):
    parent = Path(parent)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((parent / "manifest.json").read_text())
    for name, digest in manifest["access_files"].items():
        if hashlib.sha256((parent / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Access source hash mismatch")
    curbs = json.loads((parent / "curbs.geojson").read_text())
    if hashlib.sha256((parent / "curbs.geojson").read_bytes()).hexdigest() != next(
        s["sha256"] for s in manifest["sources"] if s["layer"] == "curbs"
    ):
        raise ValueError("Curb source hash mismatch")
    boundaries = json.loads((parent / "restricted-sites.geojson").read_text())
    registry = json.loads((parent / "access-registry.json").read_text())
    fwd = Transformer.from_crs(4326, 26985, always_xy=True)
    inv = Transformer.from_crs(26985, 4326, always_xy=True)

    def project(g, t):
        return shapely.transform(
            g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1]))
        )

    def address(f):
        return f["properties"].get("BLOCK_ADDRESS_COMBINED") or ""

    wh = (
        lambda a: any(
            x in a
            for x in [
                " EAST EXECUTIVE AVE NW ",
                " WEST EXECUTIVE AVE NW ",
                " ALEXANDER HAMILTON PL NW ",
            ]
        )
        or a.startswith("1600 STATE PL NW ")
        or any(
            a.startswith(str(n) + " " + street + " NW ")
            for n in [1500, 1600]
            for street in ["E ST", "PENNSYLVANIA AVE"]
        )
    )
    blue_names = [
        "AERATION RD",
        "ELECTRIC LN",
        "MAINTENANCE RD",
        "NORTH SOUTH RD",
        "OPERATIONS RD",
        "PERIMETER EAST RD",
        "PERIMETER NORTH RD",
        "PERIMETER SOUTH RD",
        "PERIMETER WEST RD",
        "SOLIDS RD",
        "WEST PRIMARY RD",
    ]
    blue = lambda a: any(a.startswith("0 " + street + " SW ") for street in blue_names)
    policies = [
        (
            "RoadReview_WH",
            "White House controlled streets",
            wh,
            "https://www.ncpc.gov/files/projects/2026/8733_East_Wing_Modernization_Project_NPS_EA_Mar2026.pdf",
            "White House EA, transportation section: staff-only Executive Avenue, State Place, Hamilton Place; public vehicles excluded on E Street and Pennsylvania Avenue between 15th and 17th. Select source block labels 1500/1600 for these two east-west streets.",
        ),
        (
            "RoadReview_CAP",
            "Capitol East Front plaza curb",
            lambda a: " CAPITOL PLZ SE " in a,
            "https://www.uscp.gov/sites/evo-subsites/www.uscp.gov/files/evo-media-document/uscp-traffic-regulations-effective-03.14.2025.pdf",
            "Section 16.7.20 limits the center of the East Front Plaza to authorized vehicles. The exact relation of the two CAPITOL PLZ SE inventory lines to that restricted center is unresolved; exclude as access_review pending field/geometry verification. No blanket Capitol Hill exclusion.",
        ),
        (
            "RoadReview_BP",
            "Blue Plains internal process roads",
            blue,
            "https://www.dcwater.com/sites/default/files/Engineering_Feasibility_Report_FY2013.pdf",
            "Access-controlled treatment plant. Only named internal process/service roads; excludes adjacent public approaches and does not classify all Blue Plains Drive. Access evidence is historical and needs periodic recheck.",
        ),
    ]
    audit = []
    for key, name, selector, url, reason in policies:
        selected = [f for f in curbs["features"] if selector(address(f))]
        if not selected:
            raise ValueError("Empty rule " + key)
        # Three-metre corridors are display footprints only; classifications use exact source IDs.
        geoms = [project(shape(f["geometry"]), fwd).buffer(3) for f in selected]
        g = project(shapely.union_all(geoms), inv)
        ids = sorted(f["properties"]["OBJECTID"] for f in selected)
        registry["sites"].append(
            dict(
                site_id=key,
                name=name,
                status="access_review" if key == "RoadReview_CAP" else "restricted",
                checked_on="2026-12-10",
                evidence_url=url,
                reason=reason,
                evidence_urls=(
                    [
                        url,
                        "https://www.nps.gov/whho/learn/management/temporary-area-closures.htm",
                    ]
                    if key == "RoadReview_WH"
                    else [url]
                ),
                boundary_source="Derived from pinned DDOT curb geometry; display corridors only",
                geometry_kind="source_curbs",
                object_ids=ids,
            )
        )
        boundaries["features"].append(
            dict(
                type="Feature",
                properties={"GIS_ID": key, "NAME": name},
                geometry=mapping(g),
            )
        )
        audit.extend(
            dict(site_id=key, object_id=f["properties"]["OBJECTID"], address=address(f))
            for f in selected
        )
    registry["policy"] = (
        "Exclude documented controlled-access interiors, source-record-specific restricted roads, and unresolved installation/boundary segments from the default comparison. Outside these masks is not certified public access."
    )
    output = destination / "restricted-sites.geojson"
    output.write_text(json.dumps(boundaries, separators=(",", ":")))
    (destination / "access-registry.json").write_text(json.dumps(registry, indent=2))
    (destination / "restricted-sites-metadata.json").write_text(
        json.dumps(
            {
                "parent_metadata": json.loads(
                    (parent / "restricted-sites-metadata.json").read_text()
                ),
                "derivation": "parking/src/expand_access.py; exact source-ID classification; 3 m corridors for display only",
                "record_selection": audit,
            },
            indent=2,
        )
    )
    (destination / "restricted-sites-source.json").write_text(
        json.dumps(
            {
                "source": "Composite of pinned DC GIS installation boundaries and DDOT curb-record geometry",
                "review_date": "2026-12-10",
                "features": len(boundaries["features"]),
                "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                "parent_access_files": manifest["access_files"],
                "curbs_sha256": hashlib.sha256(
                    (parent / "curbs.geojson").read_bytes()
                ).hexdigest(),
            },
            indent=2,
        )
    )
    print([(p[1], len([r for r in audit if r["site_id"] == p[0]])) for p in policies])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("parent")
    p.add_argument("destination")
    a = p.parse_args()
    build(a.parent, a.destination)
