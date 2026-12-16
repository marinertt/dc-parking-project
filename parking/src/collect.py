"""Download a complete, hashed DC parking evidence snapshot. Standard library only."""

from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import argparse, hashlib, json, time

BASE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/"
DATASETS = {
    "clusters": (
        "DCGIS_DATA/Administrative_Other_Boundaries_WebMercator/MapServer/17",
        "NAME,NBH_NAMES,TYPE,GIS_ID",
        "1=1",
    ),
    "licenses": (
        "FEEDS/DCRA/MapServer/0",
        "PREMISEADDRESS,ENTITYTRADENAME,SSL,GLOBALID,MAR_ID,NEIGHBORHOODCLUSTER",
        "BUSINESSACTIVITY = 'Parking Facility' AND LICENSESTATUS = 'Active'",
    ),
    "curbs": (
        "DCGIS_DATA/Transportation_Parking_WebMercator/MapServer/0",
        "GLOBALID,BLOCK_ADDRESS_COMBINED,PARKING_SPACES,PTP_POLICY_DESC,RPP_ZONE",
        "1=1",
    ),
    "meters": (
        "DCGIS_DATA/Transportation_Parking_WebMercator/MapServer/76",
        "GLOBALID,METERID,METER_TYPE,PARKING_SPACES",
        "1=1",
    ),
    "blocks": ("DCGIS_DATA/Demographic_WebMercator/MapServer/0", "GEOID,POP100", "1=1"),
    "rpp": (
        "DCGIS_DATA/Transportation_Parking_WebMercator/MapServer/79",
        "BLOCK_NAME,ROUTENAME,RPPSIDE,TOTALPARKINGLANES",
        "1=1",
    ),
}


def get(url, **params):
    for attempt in range(4):
        try:
            request = Request(
                url + "?" + urlencode(params),
                headers={"User-Agent": "SPARKTACUS-parking-research/1.0"},
            )
            with urlopen(request, timeout=100) as stream:
                data = json.load(stream)
            if "error" in data:
                raise ValueError(data["error"])
            return data
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, data):
    p.write_text(json.dumps(data, separators=(",", ":")))


def collect(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()

    def layer(item):
        name, (path, fields, where) = item
        url = BASE + path
        metadata = get(url, f="json")
        write(output / (name + "-metadata.json"), metadata)
        count = get(url + "/query", where=where, returnCountOnly="true", f="json")[
            "count"
        ]
        selection = get(url + "/query", where=where, returnIdsOnly="true", f="json")
        ids = sorted(selection["objectIds"])
        oid = selection["objectIdFieldName"]
        if len(ids) != len(set(ids)) or len(ids) != count:
            raise ValueError("Count/ID mismatch: " + name)

        def batch(chunk):
            common = dict(
                objectIds=",".join(map(str, chunk)),
                outFields=oid + "," + fields,
                where=where,
            )
            if name == "licenses":
                rows = get(url + "/query", **common, returnGeometry="false", f="json")[
                    "features"
                ]
                features = [
                    dict(type="Feature", properties=row["attributes"], geometry=None)
                    for row in rows
                ]
            else:
                result = get(
                    url + "/query",
                    **common,
                    returnGeometry="true",
                    outSR=4326,
                    f="geojson",
                )
                if result.get("exceededTransferLimit"):
                    raise ValueError("Truncated batch: " + name)
                features = result["features"]
            if sorted(f["properties"][oid] for f in features) != chunk:
                raise ValueError("Batch ID mismatch: " + name)
            return features

        with ThreadPoolExecutor(3) as pool:
            features = [
                f
                for batchrows in pool.map(
                    batch, [ids[i : i + 200] for i in range(0, len(ids), 200)]
                )
                for f in batchrows
            ]
        if name == "licenses":
            marids = sorted(
                {
                    int(f["properties"]["MAR_ID"])
                    for f in features
                    if f["properties"].get("MAR_ID")
                }
            )
            points = {}
            marrows = []
            for start in range(0, len(marids), 100):
                result = get(
                    BASE + "DCGIS_DATA/Location_WebMercator/MapServer/0/query",
                    where="MAR_ID IN ("
                    + ",".join(map(str, marids[start : start + 100]))
                    + ")",
                    outFields="MAR_ID,OBJECTID",
                    outSR=4326,
                    returnGeometry="true",
                    f="geojson",
                )
                if result.get("exceededTransferLimit"):
                    raise ValueError("Truncated MAR response")
                marrows.extend(result["features"])
            for feature in marrows:
                key = int(feature["properties"]["MAR_ID"])
                points.setdefault(key, []).append(feature["geometry"])
            for feature in features:
                key = feature["properties"].get("MAR_ID")
                matches = points.get(int(key), []) if key else []
                feature["geometry"] = matches[0] if len(matches) == 1 else None
            write(
                output / "license-address-matches.geojson",
                dict(type="FeatureCollection", features=marrows),
            )
        file = output / (name + ".geojson")
        write(file, dict(type="FeatureCollection", features=features))
        # IDs must still match at the end of each source extraction.
        final = get(url + "/query", where=where, returnIdsOnly="true", f="json")
        if sorted(final["objectIds"]) != ids:
            raise ValueError("Source ID set changed during extraction: " + name)
        print(
            name,
            count,
            "records;",
            sum(not f.get("geometry") for f in features),
            "missing geometry",
            flush=True,
        )
        return dict(
            layer=name,
            source=url,
            predicate=where,
            object_id_field=oid,
            expected=count,
            retrieved=len(features),
            missing_geometry=sum(not f.get("geometry") for f in features),
            sha256=digest(file),
            metadata_sha256=digest(output / (name + "-metadata.json")),
        )

    with ThreadPoolExecutor(3) as pool:
        sources = list(pool.map(layer, DATASETS.items()))
    manifest = dict(
        schema_version=1,
        snapshot_id=output.name,
        started_at=started,
        completed_at=datetime.now(timezone.utc).isoformat(),
        sources=sources,
        limitations=[
            "Live extraction interval; matching ID sets do not establish unchanged attributes or complete real-world inventory.",
            "License records are leads, not deduplicated physical facilities.",
        ],
    )
    write(output / "manifest.json", manifest)
    print("Complete snapshot:", output, flush=True)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "data"
        / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
    )
    collect(parser.parse_args().output)
