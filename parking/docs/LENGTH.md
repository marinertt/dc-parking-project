# Parking curb length

## Current map

- Transit-style layout: scrollable left sidebar, full-height map, map title and collapsible legend.
- Main measures: mapped curb length; curb metres per 1,000 residents.
- Main filters: neighborhood and administrative curb-evidence type.
- Advanced: line width, shading, basemap, license leads, RPP reference centerlines.
- Length only; no conversion into parking spaces.

## What is measured

- DDOT parking-inventory line geometry, including records with missing capacity fields.
- Both street sides contribute their separate mapped geometry.
- Project to EPSG:26985 (metres).
- Clip to exact source cluster polygons; shared-boundary ownership by sorted stable GIS_ID.
- Union overlapping line geometry within clusters; separate parallel sides remain separate.
- Unknown quantity does not remove a curb or its length.
- Lines outside clusters retained in a separate length ledger.
- Metres per 1,000 residents = `1000 × mapped length / 2020 residents`.
- Zero residents → no resident-based rate.

## Evidence colors

- Permit-zone record: nonempty RPP_ZONE field.
- Paid / timed policy: nonempty PTP_POLICY_DESC, except lockout policies.
- Inventory only: no permit-zone or policy field.
- Needs review: lockout wording or overlapping conflicting evidence.
- These administrative fields are not field-verified permission for every metre or time.
- RPP centerline overlay: reference only; never added to curb length.

## Geometry checks

- Computational topology grid: 0.001 m; not a claim of source accuracy.
- Record sum vs union: duplicate overlap removed.
- Cluster length + outside length compared with city union length; residual stored in verification JSON.
- Category residuals recorded; clipping/noding can introduce tiny grid effects.
- Guard tolerances: 5 m city partition; max(0.25 m, 10 ppm of cluster length) for category partition.
- Current city partition residual: approximately −0.0033 m.
- Category partition residual across the city: approximately −2.41 m, about 0.000064%.

## December 10, 2026 geometry release

- Derived release: `20261210-curb-length`.
- Parent source audit: `20261210-source-audit`; raw geometry and source hashes retained.
- City mapped inventory union: approximately 3,796.94 km.
- Inside mapped clusters: approximately 3,795.33 km.
- Outside clusters: approximately 1,617.31 m, kept separately.
- Southwest / Cluster 9: approximately 96.92 km of mapped curb inventory.
- Fourth Street SW, 1200–1400 blocks: six east/west records, approximately 979.21 m combined.
- [Executed length notebook](../notebooks/03_curb_length.ipynb).

## Limits

- Mapped inventory length is not verified usable parking length.
- Driveways, loading areas, bus stops, temporary closures, and time restrictions are not comprehensively deducted.
- Permit zones can cover areas with local restrictions; inspect signs before using a location.
- Not current availability, occupancy, or capacity.
- Earlier quantity-based audit preserved for provenance; no longer the map's primary measure.

## Area shading

- Default opacity: 75%; polygon fills above the basemap and below curb lines.
- Resident-rate bands (m/1,000): <3,000; 3,000–<4,000; 4,000–<5,000; 5,000–<6,500; 6,500–<9,000; 9,000+.
- Total-length bands (km): <25; 25–<50; 50–<75; 75–<100; 100–<150; 150+.
- Fixed descriptive bands; numerical metrics do not change.
- Zero opacity: legend says area shading is off.

- Area palette: red for lower curb ratios / higher relative pressure → muted gray-blue for higher ratios / lower relative pressure. Same severity convention as the transit view; water stays pale cyan.

## Water display

- Separate light-cyan water mask, not a length/population value.
- Source: DC GIS Waterbodies, Environment_Water layer 24.
- Mask above neighborhood fills, below street vectors; metrics and boundaries used for calculations unchanged.
- Display simplified by 1 metre with topology preserved; raw-source hash and query in `web/water-source.json`.
- Same water color on Public Transport; local transit HTML embeds the mask.
- Rebuild: `python3 parking/src/build_water.py RAW_GEOJSON METADATA_JSON PROVENANCE_JSON parking/web --transit-assets transit/transit_connectivity/assets`.

- Default measure: curb metres per 1,000 residents. Lower ratios are more severe; no arithmetic values or thresholds changed.
- Relative parking pressure is a supply/resident indicator, not observed competition or occupancy. Total-length mode remains available and is explicitly not population-normalized.

## Access-reviewed update

- Current default excludes controlled and unresolved installation segments.
- [Access method, reconciliation, evidence, and limits](ACCESS.md).
- Full cluster population is retained; remaining curb is not certified unrestricted.
