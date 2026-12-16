"""Versioned bridge-footprint and South Capitol corridor exclusion geometry."""

from pathlib import Path
import hashlib, json, re
import numpy as np
import shapely
from shapely.geometry import shape
from pyproj import Transformer
from lengths import GRID, linear


def whole_record_reason(properties):
    address = (properties.get("BLOCK_ADDRESS_COMBINED") or "").strip()
    match = re.match(r"^(\d+) SOUTH CAPITOL ST (?:SE|SW)\b", address, re.I)
    if match and int(match[1]) <= 2100:
        return "South Capitol Street: Capitol to bridge and landing"
    if re.search(r"\bBRG\b", address, re.I):
        return "Source record explicitly labeled bridge"
    return None


class BridgeExclusions:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.provenance = json.loads(
            (self.folder / "bridge-provenance.json").read_text()
        )
        raw = (self.folder / "bridge-footprints.geojson").read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.provenance["footprints_sha256"]:
            raise ValueError("Bridge footprint hash mismatch")
        transformer = Transformer.from_crs(4326, 26985, always_xy=True)
        geoms = []
        for f in json.loads(raw)["features"]:
            g = shape(f["geometry"])
            if not g.is_valid:
                g = shapely.make_valid(g)
            geoms.append(
                shapely.set_precision(
                    shapely.transform(
                        shapely.force_2d(g),
                        lambda c: np.column_stack(
                            transformer.transform(c[:, 0], c[:, 1])
                        ),
                    ),
                    GRID,
                )
            )
        for source in self.provenance["sources"]:
            if (
                hashlib.sha256(
                    (
                        self.folder
                        / ("bridge-layer-" + str(source["layer"]) + ".geojson")
                    ).read_bytes()
                ).hexdigest()
                != source["sha256"]
            ):
                raise ValueError("Bridge raw source hash mismatch")
        self.mask = shapely.set_precision(
            shapely.union_all(geoms).buffer(self.provenance["alignment_metres"]), GRID
        )
        shapely.prepare(self.mask)

    def split(self, line, properties):
        reason = whole_record_reason(properties)
        if reason:
            return shapely.LineString(), line, reason
        if not self.mask.intersects(line):
            return (
                line,
                shapely.LineString(),
                "Bridge footprint or unresolved vertical overlap",
            )
        excluded = linear(shapely.intersection(line, self.mask, grid_size=GRID))
        remaining = linear(shapely.difference(line, self.mask, grid_size=GRID))
        return remaining, excluded, "Bridge footprint or unresolved vertical overlap"

    def files(self):
        return sorted(p for p in self.folder.glob("bridge-*") if p.is_file())
