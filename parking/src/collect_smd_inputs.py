"""Freeze official SMD polygons and published 2020 Census denominators."""

from pathlib import Path
import argparse, hashlib, json, urllib.request, time
from datetime import datetime, timezone
from smd_population import read_population

BOUNDARIES = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Administrative_Other_Boundaries/MapServer/55/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"
POPULATION = "https://planning.dc.gov/sites/default/files/dc/sites/op/page_content/attachments/2023%20Single-Member%20Districts%20by%202020%20Census%20Population.xlsx"


def download(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=45) as response:
                return response.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1)


def collect(destination):
    folder = Path(destination)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = (
        json.loads((folder / "manifest.json").read_text())
        if (folder / "manifest.json").exists()
        else {"files": {}}
    )
    raw = download(BOUNDARIES)
    data = json.loads(raw)
    features = data["features"]
    ids = [f["properties"]["SMD_ID"] for f in features]
    if (
        len(features) != 345
        or len(set(ids)) != 345
        or data.get("exceededTransferLimit")
    ):
        raise ValueError("Incomplete SMD boundary export")
    for f in features:
        f["properties"] = {
            k: f["properties"][k] for k in ["SMD_ID", "ANC_ID", "NAME", "OBJECTID"]
        }
    target = folder / "smds.geojson"
    target.write_text(json.dumps(data, separators=(",", ":")))
    manifest["files"]["smds.geojson"] = dict(
        url=BOUNDARIES,
        count=len(ids),
        sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        source_download_sha256=hashlib.sha256(raw).hexdigest(),
        boundary_vintage="2023",
        preparation="Retain geometry and SMD_ID, ANC_ID, NAME, OBJECTID only.",
    )
    target = folder / "smd-population.xlsx"
    target.write_bytes(download(POPULATION))
    read_population(target, ids)
    manifest["files"]["smd-population.xlsx"] = dict(
        url=POPULATION,
        sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        description="Office of Planning 2020 population by 2023 SMD; Sheet1",
    )
    manifest["smd_downloaded_at"] = datetime.now(timezone.utc).isoformat()
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("destination")
    a = p.parse_args()
    collect(a.destination)
