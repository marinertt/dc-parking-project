# South Capitol and bridge exclusions

- Current release: `20261214-bridge-exclusions`; policy `bridge-road-v1`.
- User instruction: no parking on South Capitol Street from the Capitol through the bridge; exclude bridges from modeled curb supply.

## Exclusion rules

- Whole South Capitol Street source records in blocks 0–2100, both SE/SW sides: Capitol through bridge/landing.
- Bridge footprints additionally clip deck portions of longer southern South Capitol records. Farther-south South Capitol Street and South Capitol Terrace are separate; no name-wide deletion.
- Whole source records explicitly labeled **BRG** are excluded, covering named bridge edges even where footprint alignment is imperfect.
- Other curb lines are cut only where they overlap the bridge mask. Approaches outside the mask remain.
- A 1 m alignment buffer surrounds footprint outlines; calculations retain the existing 0.001 m precision grid in EPSG:26985.
- Bridges are removed from normal and audit supply and from all what-if sections.
- Prior highway, Wharf, Maine Avenue, Arena Stage, and controlled-site exclusions remain unchanged.

## Official geometry and uncertainty

- [DC GIS Bridges and Tunnel Entrances · layer 9](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/9).
- [DC GIS Hidden Bridges · layer 71](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/71).
- Select feature codes 1500/1501; discard deletion records; deduplicate GLOBALID → **311 footprints**.
- Tunnel entrances (1520) and pedestrian bridge footprints (1523) are outside this roadway-bridge mask.
- Footprint capture dates vary, including older mapping; the snapshot is not real-time closure or field verification.
- [DDOT bridge lines · layer 133](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/133) are archived as a reference inventory. Polygon outlines determine the mask; no width is inferred from line attributes.
- **Two-dimensional grade ambiguity:** a curb may lie beneath a deck rather than on it. These overlaps are conservatively excluded pending grade/parking review; they are not all asserted to be bridge-deck curb.
- Streets whose names contain Bridge, including Chain Bridge Road approaches, are not blanket-excluded.
- Sources, metadata, collection timestamp, object IDs, and SHA-256 hashes are frozen with the release. Complete ID-batched extraction was checked for transfer limits and missing records.

## Reconciliation

| Default scope | Before bridge policy | Current |
| --- | ---: | ---: |
| All clusters · candidate curb | 3,535.390 km | 3,486.470 km |
| Southwest / Cluster 9 · candidate curb | 68.019 km | 62.637 km |
| Southwest · m / 1,000 residents | 4,159.192 | 3,830.074 |

- Candidate supply removed: **48,920.183 m** across clusters, including **5,382.389 m** in Cluster 9.
- 523 source records affected; split records can produce multiple ledger rows. Ledger lengths are not summed as unique supply; KPIs use geometry unions.
- Population remains fixed; Cluster 9 still has 16,354 residents.
- `bridge_exclusions.csv`: source/cluster IDs, original access/evidence class, reason, and excluded projected metres.
- `cluster_access.csv`: pre-bridge baseline, bridge removal, corrected supply, and ratios.
- Rebuilt what-if geometry: **194,685 sections**, each at most 25 m.
- Notebook 10 checks the street scope, ratio changes, section reconciliation, and geometric bridge-mask intrusion.
- Remaining citywide curb still requires eligibility review. Known footprints and name rules do not constitute a complete field audit of every structure or restriction.

## Reproduce

```sh
# Fresh collection requires a new empty directory.
python3 parking/src/collect_bridges.py parking/data/NEW_BRIDGE_INPUTS
# For the pinned release, use frozen bridge inputs in its source archive.
python3 parking/src/access.py parking/data/20261213-no-highways parking/data/20261214-bridge-exclusions parking/data/20261213-no-highways/restricted-sites.geojson parking/data/20261213-no-highways/access-registry.json parking/data/20261213-no-highways/restricted-sites-metadata.json parking/data/20261213-no-highways/restricted-sites-source.json --exclude-highways --exclude-wharf --exclude-southwest-frontage --bridge-data parking/data/bridges-20261214
python3 parking/src/scenario_sections.py parking/data/20261214-bridge-exclusions parking/data/20261214-bridge-exclusions/results/scenario-sections-v1.json.gz
python3 parking/src/export_site.py parking/data/20261214-bridge-exclusions --site-root /path/to/marinertt.github.io
```

- The frozen release also contains the bridge input files; its directory can be used as `--bridge-data` when rebuilding to a different sibling output directory.
- Earlier releases and notebooks retain their original policy versions and hashes.
