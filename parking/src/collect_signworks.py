from pathlib import Path
import json, gzip, hashlib, urllib.request, urllib.parse, time
from datetime import datetime, timezone
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("output")
args = parser.parse_args()
root = Path(args.output)
root.mkdir(parents=True, exist_ok=True)
base = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DDOT/Signworks/FeatureServer/"


def get(url, **args):
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                url + "?" + urllib.parse.urlencode(args),
                headers={"Accept-Encoding": "gzip"},
            )
            with urllib.request.urlopen(req, timeout=90) as response:
                content = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    content = gzip.decompress(content)
            d = json.loads(content)
            if "error" in d:
                raise ValueError(d["error"])
            return d
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1)


(root / "metadata-1.json").write_text(json.dumps(get(base + "1", f="json")))
sources = []
for layer in [3, 4, 5, 10, 2]:
    where = "SIGNSTATUS=1" if layer == 2 else "1=1"
    ids = get(base + str(layer) + "/query", where=where, returnIdsOnly="true", f="json")
    records = []
    geom = layer in [3, 4, 10]
    fields = (
        "*"
        if layer != 2
        else "OBJECTID,SIGNID,SIGNCODE,SIGNSTATUS,BLOCKFACEKEY,STARTDAY,ENDDAY,STARTTIME,ENDTIME,HOURLIMIT,TIMEBANDID"
    )
    for i in range(0, len(ids["objectIds"]), 1000):
        chunk = ids["objectIds"][i : i + 1000]
        d = get(
            base + str(layer) + "/query",
            objectIds=",".join(map(str, chunk)),
            outFields=fields,
            returnGeometry=str(geom).lower(),
            outSR=4326,
            f="geojson" if geom else "json",
        )
        assert not d.get("exceededTransferLimit")
        rows = d["features"]
        actual = [
            r["properties" if geom else "attributes"][ids["objectIdFieldName"]]
            for r in rows
        ]
        assert sorted(actual) == sorted(chunk)
        records.extend(rows if geom else [r["attributes"] for r in rows])
        if i % 20000 == 0:
            print(
                "Layer",
                layer,
                "records",
                i + len(chunk),
                "/",
                len(ids["objectIds"]),
                flush=True,
            )
    filename = "layer-" + str(layer) + ".json.gz"
    raw = gzip.compress(
        json.dumps(
            (
                dict(type="FeatureCollection", features=records)
                if geom
                else dict(records=records)
            ),
            separators=(",", ":"),
        ).encode(),
        mtime=0,
    )
    (root / filename).write_bytes(raw)
    (root / ("metadata-" + str(layer) + ".json")).write_text(
        json.dumps(get(base + str(layer), f="json"))
    )
    sources.append(
        dict(
            layer=layer,
            url=base + str(layer),
            where=where,
            count=len(records),
            filename=filename,
            sha256=hashlib.sha256(raw).hexdigest(),
        )
    )
    print("DONE", layer, len(records), "bytes", len(raw), flush=True)
(root / "manifest.json").write_text(
    json.dumps(
        dict(downloaded_at=datetime.now(timezone.utc).isoformat(), sources=sources),
        indent=2,
    )
)
