from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
import json
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).parent
BASE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/163/query"


def get(**kw):
    with urlopen(BASE + "?" + urlencode(dict(f="json", **kw)), timeout=60) as r:
        d = json.load(r)
    if "error" in d:
        raise RuntimeError(d["error"])
    return d


ids = sorted(get(where="1=1", returnIdsOnly="true")["objectIds"])


def batch(chunk):
    d = get(
        objectIds=",".join(map(str, chunk)),
        outFields="OBJECTID,ROUTEID,BLOCK_NAME,STREETNAME,STREETTYPE,WARD_ID,ROADTYPE,FROMMEASURE,TOMEASURE",
        returnGeometry="false",
    )
    assert {r["attributes"]["OBJECTID"] for r in d["features"]} == set(chunk)
    return [r["attributes"] for r in d["features"]]


with ThreadPoolExecutor(max_workers=4) as pool:
    records = [
        r
        for batchrows in pool.map(
            batch, [ids[i : i + 500] for i in range(0, len(ids), 500)]
        )
        for r in batchrows
    ]
(ROOT / "inputs" / "street_names.json").write_text(
    json.dumps(records, separators=(",", ":"))
)
(ROOT / "assets").mkdir(exist_ok=True)
for filename in ["leaflet.js", "leaflet.css", "../LICENSE"]:
    with urlopen("https://unpkg.com/leaflet@1.9.4/dist/" + filename, timeout=30) as r:
        (
            ROOT
            / "assets"
            / ("LEAFLET-LICENSE.txt" if filename == "../LICENSE" else filename)
        ).write_bytes(r.read())
print("Downloaded", len(records), "street-name records and Leaflet 1.9.4 assets.")
