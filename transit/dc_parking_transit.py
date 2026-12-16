"""WMATA GTFS download and route-coverage screening; standard library only.

This is a bounding-box screen, not a walking or transfer router.
"""

import argparse
import csv
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import statistics
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parent
BBOX = (-77.028, 38.872, -77.012, 38.883)
REQUIRED = {"routes.txt", "stops.txt", "trips.txt", "stop_times.txt"}


def rows(z, name):
    if name in z.namelist():
        with z.open(name) as raw:
            yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig"))


def api_key():
    key = os.environ.get("WMATA_API_KEY", "").strip()
    if not key and (ROOT.parent / ".env").exists():
        for line in (ROOT.parent / ".env").read_text().splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "WMATA_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        raise ValueError("Set WMATA_API_KEY or put it in the ignored local .env file.")
    return key


def download(directory):
    directory.mkdir(parents=True, exist_ok=True)
    key = api_key()
    for mode in ("bus", "rail"):
        url = f"https://api.wmata.com/gtfs/{mode}-gtfs-static.zip"
        request = Request(url, headers={"api_key": key})
        with urlopen(request, timeout=60) as response:
            content = response.read()
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            if REQUIRED - set(z.namelist()):
                raise ValueError(f"{mode}: incomplete GTFS archive")
        target = directory / f"{mode}-gtfs-static.zip"
        target.write_bytes(content)
        target.with_suffix(".metadata.json").write_text(
            json.dumps(
                {
                    "url": url,
                    "downloaded_at": datetime.now(timezone.utc).isoformat(),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "bytes": len(content),
                },
                indent=2,
            )
        )
        print(f"Downloaded {mode} GTFS ({len(content):,} bytes).")


def active_services(z, date):
    weekday = datetime.strptime(date, "%Y%m%d").strftime("%A").lower()
    active = {
        r["service_id"]
        for r in rows(z, "calendar.txt")
        if r["start_date"] <= date <= r["end_date"] and r[weekday] == "1"
    }
    for r in rows(z, "calendar_dates.txt"):
        if r["date"] == date:
            if r["exception_type"] == "1":
                active.add(r["service_id"])
            elif r["exception_type"] == "2":
                active.discard(r["service_id"])
    return active


def seconds(value):
    if not value:
        return None
    h, m, s = map(int, value.split(":"))
    return h * 3600 + m * 60 + s


def write_csv(path, records, fields):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def screen(directory, output, date, start="19:00:00", end="21:00:00"):
    datetime.strptime(date, "%Y%m%d")
    lo, hi = seconds(start), seconds(end)
    if not 0 <= lo < hi:
        raise ValueError("Window must have start < end in GTFS service-day time.")
    output.mkdir(parents=True, exist_ok=True)
    summary, destinations, frequencies, manifest = [], [], [], []
    for mode in ("bus", "rail"):
        path = directory / f"{mode}-gtfs-static.zip"
        with zipfile.ZipFile(path) as z:
            if REQUIRED - set(z.namelist()):
                raise ValueError(f"{mode}: missing required GTFS tables")
            info = list(rows(z, "feed_info.txt"))
            for item in info:
                if (
                    item.get("feed_start_date", date) > date
                    or item.get("feed_end_date", date) < date
                ):
                    raise ValueError(f"{mode}: date outside advertised feed coverage")
            # WMATA currently uses explicit stop times. Fail rather than silently
            # undercount if frequency-based trips are introduced in a later feed.
            if any(rows(z, "frequencies.txt")):
                raise ValueError(
                    "Frequency-based trips require expansion before screening."
                )
            services = active_services(z, date)
            if not services:
                raise ValueError(f"{mode}: no active services on {date}")
            routes = {r["route_id"]: r for r in rows(z, "routes.txt")}
            stops = {r["stop_id"]: r for r in rows(z, "stops.txt")}
            west, south, east, north = BBOX
            local = {
                sid
                for sid, r in stops.items()
                if r.get("stop_lon")
                and r.get("stop_lat")
                and west <= float(r["stop_lon"]) <= east
                and south <= float(r["stop_lat"]) <= north
            }
            trips = {
                r["trip_id"]: r
                for r in rows(z, "trips.txt")
                if r["service_id"] in services
            }
            boards, departures = {}, defaultdict(set)
            for r in rows(z, "stop_times.txt"):
                trip = trips.get(r["trip_id"])
                if (
                    trip is None
                    or r["stop_id"] not in local
                    or r.get("pickup_type", "0") not in ("", "0")
                ):
                    continue
                t = seconds(r["departure_time"])
                if t is not None and lo <= t < hi:
                    tid, seq = r["trip_id"], int(r["stop_sequence"])
                    boards[tid] = min(seq, boards.get(tid, seq))
                    departures[
                        (trip["route_id"], trip.get("direction_id", ""), r["stop_id"])
                    ].add(t)
            reached = defaultdict(set)
            for r in rows(z, "stop_times.txt"):
                tid = r["trip_id"]
                if tid not in boards or int(r["stop_sequence"]) <= boards[tid]:
                    continue
                if r.get("drop_off_type", "0") not in ("", "0"):
                    continue
                stop = stops[r["stop_id"]]
                destination_id = stop.get("parent_station") or r["stop_id"]
                reached[trips[tid]["route_id"]].add(destination_id)
            route_trips = defaultdict(set)
            for tid in boards:
                route_trips[trips[tid]["route_id"]].add(tid)
            for rid in sorted(route_trips):
                route = routes[rid]
                summary.append(
                    dict(
                        mode=mode,
                        route_id=rid,
                        route_name=route["route_long_name"],
                        boarding_trips=len(route_trips[rid]),
                        local_boarding_stops=len(
                            {s for route_id, d, s in departures if route_id == rid}
                        ),
                        downstream_destination_stops=len(reached[rid]),
                    )
                )
                for sid in sorted(reached[rid]):
                    stop = stops[sid]
                    destinations.append(
                        dict(
                            mode=mode,
                            route_id=rid,
                            stop_id=sid,
                            stop_name=stop["stop_name"],
                            latitude=stop["stop_lat"],
                            longitude=stop["stop_lon"],
                        )
                    )
            for (rid, direction, sid), times in sorted(departures.items()):
                times = sorted(times)
                gaps = [(b - a) / 60 for a, b in zip(times, times[1:])]
                frequencies.append(
                    dict(
                        mode=mode,
                        route_id=rid,
                        direction_id=direction,
                        stop_id=sid,
                        stop_name=stops[sid]["stop_name"],
                        departures=len(times),
                        median_gap_minutes=(
                            round(statistics.median(gaps), 1) if gaps else ""
                        ),
                        max_gap_minutes=round(max(gaps), 1) if gaps else "",
                        frequency_flag=(
                            "fewer than two departures"
                            if not gaps
                            else (
                                "gap over 20 minutes"
                                if max(gaps) > 20
                                else "observed gaps <=20 minutes"
                            )
                        ),
                    )
                )
            manifest.append(
                dict(
                    mode=mode,
                    feed_info=info,
                    active_services=len(services),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                )
            )
    write_csv(
        output / "route_inventory.csv",
        summary,
        [
            "mode",
            "route_id",
            "route_name",
            "boarding_trips",
            "local_boarding_stops",
            "downstream_destination_stops",
        ],
    )
    write_csv(
        output / "direct_destination_stops.csv",
        destinations,
        ["mode", "route_id", "stop_id", "stop_name", "latitude", "longitude"],
    )
    write_csv(
        output / "stop_frequency.csv",
        frequencies,
        [
            "mode",
            "route_id",
            "direction_id",
            "stop_id",
            "stop_name",
            "departures",
            "median_gap_minutes",
            "max_gap_minutes",
            "frequency_flag",
        ],
    )
    (output / "manifest.json").write_text(
        json.dumps(
            dict(
                date=date,
                window=[start, end],
                timezone="America/New_York",
                bbox=BBOX,
                feeds=manifest,
            ),
            indent=2,
        )
    )
    lines = [
        f"# Southwest transit screen: {date}",
        "",
        f"Boarding window: {start}–{end}, America/New_York. Study rectangle: {BBOX}.",
        "",
        "| Mode | Route | Name | Boarding trips | Direct destination stops/stations |",
        "|---|---|---|---:|---:|",
    ]
    for r in summary:
        lines.append(
            f"| {r['mode']} | {r['route_id']} | {r['route_name']} | {r['boarding_trips']} | {r['downstream_destination_stops']} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "Routes have at least one scheduled, regular pickup inside the study rectangle in the boarding window. "
        "Count each route once, not once per direction or trip. Trips use the selected service date, including calendar exceptions.",
        "",
        "Destination stops are downstream on the same boarded trip; arrival can occur after the boarding window. "
        "Rail platforms are combined using parent stations. Destination counts overlap across routes and must not be added. "
        "These are served stops, not measured neighborhood areas or confirmed door-to-door accessibility.",
        "",
        "Frequency is scheduled departure spacing at each local stop, route and direction. "
        "Only gaps between departures within the window are measured; boundary waits and real-world reliability are unknown. "
        "The 20-minute flag is a screening choice, not an agency standard.",
        "",
        "This screen does not validate walking access, station entrance hours, platform access, transfers, "
        "return trips or disruptions. A route crossing the rectangle without an eligible stop is excluded. "
        "Next: connect residential origins to pedestrian paths and overlay destination catchments with neighborhood boundaries; "
        "use a timetable router for usable one-transfer connections.",
        "",
        "Source: https://www.wmata.com/about/developers.html. Feed hashes and versions are in manifest.json.",
    ]
    (output / "report.md").write_text("\n".join(lines) + "\n")
    print(
        f"{date}: {sum(r['mode']=='bus' for r in summary)} bus routes; "
        f"{sum(r['mode']=='rail' for r in summary)} rail lines. Results: {output}"
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--date", default="20261209", help="GTFS service date YYYYMMDD")
    parser.add_argument("--start", default="19:00:00")
    parser.add_argument("--end", default="21:00:00")
    args = parser.parse_args()
    directory = ROOT / "transit_data"
    if args.download:
        download(directory)
    screen(
        directory, ROOT / "transit_results" / args.date, args.date, args.start, args.end
    )
