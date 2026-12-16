"""Build a display-only water mask from DC GIS planimetric polygons."""

from pathlib import Path
from datetime import datetime, timezone
import argparse, hashlib, json, shutil
import numpy as np
import shapely
from shapely.geometry import shape, mapping, box
from pyproj import Transformer


def build(raw, metadata, provenance, output):
    raw = Path(raw)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    dataset = json.loads(raw.read_text())
    fwd = Transformer.from_crs(4326, 26985, always_xy=True)
    inv = Transformer.from_crs(26985, 4326, always_xy=True)
    project = lambda g, t: shapely.transform(
        shapely.force_2d(g), lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1]))
    )
    geometries = []
    for feature in dataset["features"]:
        if not feature.get("geometry"):
            continue
        geometry = shapely.force_2d(shape(feature["geometry"]))
        if not geometry.is_valid:
            geometry = shapely.make_valid(geometry)
        geometries.append(geometry)
    water = shapely.union_all(geometries).intersection(box(-77.2, 38.70, -76.8, 39.07))
    water = project(
        shapely.simplify(project(water, fwd), 1.0, preserve_topology=True), inv
    )
    water = shapely.transform(water, lambda coords: np.round(coords, 6))
    document = dict(
        type="FeatureCollection",
        features=[
            dict(
                type="Feature",
                properties={"name": "Water · not a parking or population value"},
                geometry=mapping(water),
            )
        ],
    )
    target = output / "water.geojson"
    target.write_text(json.dumps(document, separators=(",", ":")))
    info = json.loads(Path(provenance).read_text())
    info.update(
        metadata_sha256=hashlib.sha256(Path(metadata).read_bytes()).hexdigest(),
        display_only=True,
        simplification_metres=1.0,
        output_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        feature_metadata="FEATURECODE, DESCRIPTION, CAPTUREYEAR in the original DC GIS layer",
        style="Light cyan; opaque mask above area shading, below street vectors",
    )
    (output / "water-source.json").write_text(json.dumps(info, indent=2))
    print("Display water bytes:", target.stat().st_size)
    for name, point in [
        ("Potomac", (-77.056934, 38.889325)),
        ("Potomac south", (-77.03, 38.85)),
        ("Anacostia", (-77.002, 38.87)),
    ]:
        print(name, water.covers(shapely.Point(*point)))
    return document


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("metadata", type=Path)
    p.add_argument("provenance", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--transit-assets", type=Path)
    a = p.parse_args()
    build(a.raw, a.metadata, a.provenance, a.output)
    if a.transit_assets:
        a.transit_assets.mkdir(parents=True, exist_ok=True)
        for name in ["water.geojson", "water-source.json"]:
            shutil.copy2(a.output / name, a.transit_assets / name)
