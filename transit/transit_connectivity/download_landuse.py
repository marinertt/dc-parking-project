"""Download the public DC Existing Land Use parcel layer with completeness checks."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SOURCE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Planning_Landuse_and_Zoning_WebMercator/MapServer/4"


def query(**params):
    request = Request(SOURCE + "/query", data=urlencode(params).encode())
    for attempt in range(4):
        try:
            with urlopen(request, timeout=60) as response:
                result = json.load(response)
            if "error" in result:
                raise RuntimeError(result["error"])
            return result
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def download(output):
    output.mkdir(parents=True, exist_ok=True)
    ids = sorted(query(f="json", where="1=1", returnIdsOnly="true")["objectIds"])

    def batch(chunk):
        result = query(
            f="geojson",
            objectIds=",".join(map(str, chunk)),
            outFields="OBJECTID,PRIMARYLU,USECODE,LAST_EDITED_DATE",
            returnGeometry="true",
            outSR=4326,
        )
        features = result["features"]
        if {r["properties"]["OBJECTID"] for r in features} != set(chunk) or len(
            features
        ) != len(chunk):
            raise ValueError("Incomplete land-use batch")
        return features

    features = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, records in enumerate(
            pool.map(batch, [ids[j : j + 500] for j in range(0, len(ids), 500)])
        ):
            features.extend(records)
            if i % 25 == 0:
                print(f"Downloaded {len(features):,}/{len(ids):,} parcels", flush=True)
    path = output / "landuse.geojson"
    path.write_text(
        json.dumps(
            dict(type="FeatureCollection", features=features), separators=(",", ":")
        )
    )
    meta = dict(
        source=SOURCE,
        downloaded_at=datetime.now(timezone.utc).isoformat(),
        records=len(features),
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        fields=["OBJECTID", "PRIMARYLU", "USECODE", "LAST_EDITED_DATE"],
        crs="EPSG:4326",
    )
    (output / "landuse_manifest.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).resolve().parent / "inputs"
    )
    download(parser.parse_args().output)
