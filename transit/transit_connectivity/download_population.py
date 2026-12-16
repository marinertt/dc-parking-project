"""Download official housing points, Census blocks and ACS summary tables.

Uses public Census summary-file downloads; no Census API key is required.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
ADDRESS_SOURCE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Location_WebMercator/MapServer/0"
BLOCK_SOURCE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Demographic_WebMercator/MapServer/0"
ACS_BASE = "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/"
ADDRESS_WHERE = "STATUS = 'ACTIVE' AND BUILDING = 'Y' AND RESIDENTIAL_TYPE IN ('RESIDENTIAL','MIXED USE')"


def request_json(source, **params):
    req = Request(source + "/query", data=urlencode(params).encode())
    for attempt in range(4):
        try:
            with urlopen(req, timeout=60) as response:
                result = json.load(response)
            if "error" in result:
                raise RuntimeError(result["error"])
            return result
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def spatial(source, where, fields, path):
    ids = sorted(
        request_json(source, f="json", where=where, returnIdsOnly="true")["objectIds"]
    )

    def batch(chunk):
        data = request_json(
            source,
            f="geojson",
            objectIds=",".join(map(str, chunk)),
            outFields=",".join(fields),
            returnGeometry="true",
            outSR=4326,
        )
        rows = data["features"]
        if {r["properties"]["OBJECTID"] for r in rows} != set(chunk) or len(
            rows
        ) != len(chunk):
            raise ValueError("Incomplete spatial batch")
        return rows

    features = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, rows in enumerate(
            pool.map(batch, [ids[j : j + 500] for j in range(0, len(ids), 500)])
        ):
            features.extend(rows)
            if i % 40 == 0:
                print(f"{path.stem}: {len(features):,}/{len(ids):,}", flush=True)
    path.write_text(
        json.dumps(
            dict(type="FeatureCollection", features=features), separators=(",", ":")
        )
    )
    return dict(
        source=source,
        where=where,
        records=len(features),
        fields=fields,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        crs="EPSG:4326",
    )


def acs_table(table, output):
    url = ACS_BASE + f"acsdt5y2024-{table.lower()}.dat"
    raw = output / f"acs2024_{table.lower()}.dat"
    with urlopen(url, timeout=90) as response, raw.open("wb") as stream:
        while chunk := response.read(1024 * 1024):
            stream.write(chunk)
    rows = []
    with raw.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="|")
        for row in reader:
            geoid = row.get("GEO_ID") or row.get("GEOID")
            if geoid and (
                geoid.startswith("1500000US11")
                or geoid.startswith("1400000US11")
                or geoid == "0500000US11001"
            ):
                rows.append(row)
    if not rows:
        raise ValueError(
            f"{table}: no DC block groups/tracts found; inspect table schema"
        )
    (output / f"acs2024_{table.lower()}_dc.json").write_text(
        json.dumps(rows, separators=(",", ":"))
    )
    return dict(
        source=url,
        dc_records=len(rows),
        sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
        subset_sha256=hashlib.sha256(
            (output / f"acs2024_{table.lower()}_dc.json").read_bytes()
        ).hexdigest(),
    )


def download(output):
    output.mkdir(parents=True, exist_ok=True)
    jobs = {
        "housing_addresses.geojson": lambda: spatial(
            ADDRESS_SOURCE,
            ADDRESS_WHERE,
            [
                "OBJECTID",
                "MAR_ID",
                "ADDRESS",
                "ADDRESS_TYPE",
                "RESIDENTIAL_TYPE",
                "PLACEMENT",
                "SSL",
                "SSL_ALIGNMENT",
                "ROUTEID",
                "BLOCKKEY",
                "HOUSING_UNIT_COUNT",
                "RESIDENTIAL_UNIT_COUNT",
                "CREATED_DATE",
                "LAST_EDITED_DATE",
            ],
            output / "housing_addresses.geojson",
        ),
        "census_blocks_population.geojson": lambda: spatial(
            BLOCK_SOURCE,
            "1=1",
            [
                "OBJECTID",
                "GEOID",
                "GEOCODE",
                "TRACT",
                "BLKGRP",
                "BLOCK",
                "P0010001",
                "P0050001",
                "H0010001",
                "H0010002",
                "H0010003",
                "ALAND",
            ],
            output / "census_blocks_population.geojson",
        ),
        "acs_b25002": lambda: acs_table("B25002", output),
        "acs_b25008": lambda: acs_table("B25008", output),
    }

    def run(item):
        name, fn = item
        return name, fn()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = dict(pool.map(run, jobs.items()))
    metadata = dict(
        downloaded_at=datetime.now(timezone.utc).isoformat(),
        acs_period="2020–2024 ACS 5-year",
        sources=results,
    )
    (output / "population_sources.json").write_text(json.dumps(metadata, indent=2))
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "inputs")
    download(parser.parse_args().output)
