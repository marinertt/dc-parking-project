"""Freeze complete DC GIS bridge inputs for a new eligibility review."""

from pathlib import Path
from datetime import datetime, timezone
import argparse, hashlib, json
from urllib.request import urlopen
from urllib.parse import urlencode

BASE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/"


def collect(output):
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use a new empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    sources = []
    features = []
    seen = set()

    def get(url, **args):
        with urlopen(url + "?" + urlencode(args), timeout=90) as response:
            data = json.load(response)
        if "error" in data:
            raise ValueError(data["error"])
        return data

    for layer in [9, 71, 133]:
        base = BASE + str(layer)
        metadata = get(base, f="json")
        meta = output / ("bridge-metadata-" + str(layer) + ".json")
        meta.write_text(json.dumps(metadata, indent=2))
        ids = get(base + "/query", where="1=1", returnIdsOnly="true", f="json")
        rows = []
        for i in range(0, len(ids["objectIds"]), 100):
            chunk = ids["objectIds"][i : i + 100]
            data = get(
                base + "/query",
                objectIds=",".join(map(str, chunk)),
                outFields="*",
                outSR=4326,
                f="geojson",
            )
            if data.get("exceededTransferLimit") or sorted(
                f["properties"][ids["objectIdFieldName"]] for f in data["features"]
            ) != sorted(chunk):
                raise ValueError("Incomplete bridge extraction")
            rows.extend(data["features"])
        file = output / ("bridge-layer-" + str(layer) + ".geojson")
        file.write_text(
            json.dumps(
                dict(type="FeatureCollection", features=rows), separators=(",", ":")
            )
        )
        sources.append(
            dict(
                layer=layer,
                url=base,
                features=len(rows),
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                metadata_sha256=hashlib.sha256(meta.read_bytes()).hexdigest(),
            )
        )
        if layer in [9, 71]:
            for feature in rows:
                p = feature["properties"]
                key = p.get("GLOBALID") or str(layer) + ":" + str(p["OBJECTID"])
                if (
                    p.get("FEATURECODE") not in (1500, 1501)
                    or p.get("CAPTUREACTION") == "D"
                    or key in seen
                ):
                    continue
                seen.add(key)
                p.update(source_layer=layer, bridge_key=key)
                features.append(feature)
    footprint = output / "bridge-footprints.geojson"
    footprint.write_text(
        json.dumps(
            dict(type="FeatureCollection", features=features), separators=(",", ":")
        )
    )
    provenance = dict(
        downloaded_at=datetime.now(timezone.utc).isoformat(),
        sources=sources,
        rule="bridge-road-v1",
        selected_codes=[1500, 1501],
        deleted_features_excluded=True,
        deduplication="GLOBALID",
        footprint_count=len(features),
        alignment_metres=1.0,
        footprints_sha256=hashlib.sha256(footprint.read_bytes()).hexdigest(),
        south_capitol_max_source_block=2100,
        grade_policy="Exclude footprint overlap pending grade review; two-dimensional curb data cannot certify whether a curb is on or beneath a deck.",
    )
    (output / "bridge-provenance.json").write_text(json.dumps(provenance, indent=2))
    return provenance


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(collect(args.output), indent=2))
