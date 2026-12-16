"""Freeze official 2022 ward and 2023 ANC geometry for map calculations."""

from pathlib import Path
import argparse, json, urllib.request, urllib.parse, time, hashlib
from datetime import datetime, timezone

BASE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Administrative_Other_Boundaries/MapServer/"


def collect(destination):
    folder = Path(destination)
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for layer, name, fields, expected in [
        (53, "wards.geojson", "WARD,NAME,WARD_ID,OBJECTID", 8),
        (54, "ancs.geojson", "ANC_ID,NAME,GIS_ID,OBJECTID", 46),
    ]:
        url = (
            BASE
            + str(layer)
            + "/query?"
            + urllib.parse.urlencode(
                dict(where="1=1", outFields=fields, outSR=4326, f="geojson")
            )
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=45) as response:
                    raw = response.read()
                data = json.loads(raw)
                if "error" in data:
                    raise ValueError(data["error"])
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(1)
        rows = data["features"]
        assert (
            len(rows) == expected
            and len({r["properties"]["OBJECTID"] for r in rows}) == expected
            and not data.get("exceededTransferLimit")
        )
        (folder / name).write_bytes(raw)
        files[name] = dict(
            url=url,
            count=len(rows),
            sha256=hashlib.sha256(raw).hexdigest(),
            boundary_vintage="2022" if layer == 53 else "2023",
        )
    (folder / "manifest.json").write_text(
        json.dumps(
            dict(downloaded_at=datetime.now(timezone.utc).isoformat(), files=files),
            indent=2,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("destination")
    a = p.parse_args()
    collect(a.destination)
