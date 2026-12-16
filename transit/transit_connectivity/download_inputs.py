from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlencode
import json, hashlib, time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

OUT = Path(__file__).parent / "inputs"
OUT.mkdir(exist_ok=True)
BASE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/164/query"


def arc(**kwargs):
    request = Request(BASE, data=urlencode(dict(f="json", **kwargs)).encode())
    for attempt in range(4):
        try:
            with urlopen(request, timeout=60) as r:
                data = json.load(r)
            break
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    if "error" in data:
        raise RuntimeError(data["error"])
    return data


def faces():
    selection = arc(where="1=1", returnIdsOnly="true")
    ids = sorted(selection["objectIds"])
    allrows = []

    def batch(chunk):
        data = arc(
            objectIds=",".join(map(str, chunk)),
            outFields="OBJECTID,BLOCKFACEKEY,ROUTEID,SIDE,MEAS_FROM,MEAS_TO",
            returnGeometry="true",
            outSR=4326,
        )
        assert {f["attributes"]["OBJECTID"] for f in data["features"]} == set(chunk)
        return data["features"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        for rows in pool.map(
            batch, [ids[i : i + 400] for i in range(0, len(ids), 400)]
        ):
            allrows.extend(rows)
    (OUT / "blockfaces.json").write_text(json.dumps(allrows, separators=(",", ":")))
    return dict(source=BASE, rows=len(allrows))


def osm():
    query = '[out:json][timeout:180];way["highway"](38.775,-77.135,39.010,-76.895);(._;>;);out body;'
    request = Request(
        "https://overpass-api.de/api/interpreter",
        data=urlencode({"data": query}).encode(),
        headers={"User-Agent": "DC-parking-connectivity-research/1.0"},
    )
    with urlopen(request, timeout=210) as r:
        data = json.load(r)
    if data.get("remark"):
        raise RuntimeError(data["remark"])
    (OUT / "osm_walk.json").write_text(json.dumps(data, separators=(",", ":")))
    return dict(
        source="https://overpass-api.de/api/interpreter",
        query=query,
        elements=len(data["elements"]),
        osm_timestamp=data.get("osm3s", {}).get("timestamp_osm_base"),
    )


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(lambda f: f(), [faces, osm]))
    meta = dict(downloaded_at=datetime.now(timezone.utc).isoformat(), sources=result)
    for name in ["blockfaces.json", "osm_walk.json"]:
        meta[name] = dict(
            sha256=hashlib.sha256((OUT / name).read_bytes()).hexdigest(),
            bytes=(OUT / name).stat().st_size,
        )
    (OUT / "manifest.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))
