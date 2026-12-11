# Transit map pipeline

- [Live map](https://www.sparktacus.io/dc-transit/)
- [Calculation notebooks](../notebooks/README.md)
- [Formula reference](../../docs/CALCULATIONS.md)
- [Sources / licenses](../../docs/SOURCES.md)

## Pipeline

1. Download DDOT geometry, OSM walking network, WMATA schedules.
2. Count eligible scheduled departures by route, direction, and time window.
3. Link curb midpoints to stops / station entrances over the walking graph.
4. Calculate distance-weighted frequency, route breadth, and access score.
5. Classify parcel frontage; model residents from housing units and ACS rates.
6. Repeat adjacent whole-block population in each face's service ratios.
7. Render population colors, street colors/widths, filters, and CSV exports.

## Local build

- Run commands from the repository root.
- Cached map build: Python standard library; no API key.
- Spatial preprocessing: Shapely 2.1+ and NumPy.
- Fresh downloads: network access; WMATA feed download uses `WMATA_API_KEY` in `.env`.
- Full walking-network preprocessing can take several minutes.

```sh
python3 transit/dc_parking_transit.py --download
python3 transit/transit_connectivity/download_inputs.py
python3 transit/transit_connectivity/download_extras.py
python3 transit/transit_connectivity/download_landuse.py
python3 transit/transit_connectivity/download_population.py
python3 transit/transit_connectivity/classify_landuse.py
python3 transit/transit_connectivity/model_population.py
python3 transit/transit_connectivity/build_heatmap.py --project transit
python3 transit/transit_connectivity/serve_heatmap.py
```

- Download WMATA bus/rail GTFS with `dc_parking_transit.py`; run `python3 transit/dc_parking_transit.py --help` for supported arguments.
- Inspect downloader help/source before a fresh rebuild; large caches are excluded from Git.

## Refresh from caches

```sh
python3 transit/transit_connectivity/refresh_landuse_map.py
python3 transit/transit_connectivity/refresh_population_map.py
python3 transit/transit_connectivity/refresh_ratios.py
```

- `refresh_ratios.py`: rebuild map / exports from the existing payload; no redownload.
- Preserve `inputs/` hashes when updating geometry or population caches.
- Recompute spatial matches after changing source geometry.

## Defaults

- Walk: **720 m / 10 minutes**, at 1.2 m/s.
- Maximum walking-network snap: **40 m**.
- Distance decay: **exp(−distance / 360 m)**.
- Score: **70% frequency / 30% effective routes**.
- Reference values: **20 departures/hour**, **6 effective routes**.
- Street color: whole-block residents / weighted departure/hour.
- Street width: distinct route count; optional frequency / effective routes.
- Composite score and residents-per-score ratio: advanced options.
- Population source: modeled household residents; optional 2020 Census total.
- Default window: weekday evening, December 9, 2026.

## Artifacts

- `inputs/`: cached public inputs and match provenance; ignored.
- `output/dc_transit_heatmap.html`: local interactive map; ignored.
- `output/heatmap_data.json.gz`: aggregate map payload; ignored.
- `output/blockface_scores_*.csv`: five default-window exports; ignored.
- `output/frequency_route_analysis/`: notebook analysis tables; ignored.
- `assets/`: pinned Leaflet 1.9.4 and BSD license.

## Publication

- Site repo: [marinertt.github.io](https://github.com/marinertt/marinertt.github.io).
- Import public map artifacts with the site's `scripts/import_transit_map.py`.
- Publish aggregate payload + map assets; exclude `.env`, raw address inputs, and local environments.
- Preserve OpenStreetMap attribution, ODbL obligations, and Leaflet license.
- Keep snapshot dates and guide text synchronized.

## Historical material

- [Original detailed methodology](../../docs/archive/transit_methodology_history.md): historical record; some UI descriptions are superseded.
- [Original parking research plan](../../docs/archive/dc_parking_research_plan.md).

- Ratio range controls: optional inclusive minimum / maximum; blank bounds show all streets. Applied ranges select calculated numeric ratios; no-service and missing-ratio streets remain distinct on the unfiltered map.

## Control groups

- Visible: map measure, service window, walking distance, frontage land use.
- Advanced filters: bus/rail, optional ratio ranges, resident-count source, match quality, map appearance, composite-score options.
- Map appearance: street color/thickness, block opacity, basemap.
- Advanced sections start collapsed; closing a section preserves settings.

- Water: separate light-cyan DC GIS mask above population shading, below streets; display only. Source provenance in `assets/water-source.json`.

- Severity colors: weaker transport / more residents relative to service → red; stronger connections / lower pressure → muted cool colors. Applies to the advanced composite-connection color option too.
