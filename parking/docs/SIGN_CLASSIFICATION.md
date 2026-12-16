> Current category combinations and removals use the [shared-interval explorer](RULE_EXPLORER.md). Earlier geometry-only totals below remain historical.

# Parking-sign and curb-rule classification

- Standard: [OMF Curb Data Specification 1.1.0](https://github.com/openmobilityfoundation/curb-data-specification/tree/1.1.0/curbs).
- Source: [DDOT Signworks](https://maps2.dcgis.dc.gov/dcgis/rest/services/DDOT/Signworks/FeatureServer).
- Implementation: CDS-aligned translation; not a complete CDS API or a legal availability determination.
- Review: [Color and sign-code catalog](../web/sign-classifications.html).

## Why a local translation is necessary

- CDS supplies activities, user classes, conditions, and schedules; no mandatory color palette for these map categories.
- Twenty-four project display categories; original code, description, group, text, IDs, and schedule fields retained.
- DC no-standing rules remain distinct; CDS has no direct no-standing activity.
- Local permit and official-vehicle classes use `dc_` prefixes.
- `ERROR` is a source group, not a parking rule. Descriptive templates can identify accessible, loading, paid, or other rules.
- Abbreviations without verified meanings stay unresolved.
- Display colors describe rule types; not official curb-paint colors, availability, or severity scores.

## Attachment to the curb

- Join native ParkingZones sign references to SIGNID prefixes, constrained by block-face key and sign code.
- Keep ambiguous or missing joins flagged; no nearest-sign guess.
- Retain native zone geometry, side, measures, exceptions, and multiple rules.
- Segmented-zone references do not match any ParkingZones IDs in this download. All 14,541 native segmented records remain unresolved.
- Do not repair mismatched generations using proximity or numeric suffixes.
- Native NoZone sections mean missing derived rules, not unrestricted parking.
- Native offsets and route measures are reference geometry; not newly verified physical curb lengths.

## Rule evaluation limits

- Keep overlapping rules together; striped rendering is suggested for multiple categories.
- Decode DDOT day/time domains; codes are not literal times.
- Blank time values do not mean all day. Overnight schedules retained.
- Sweeping, snow, school, and event conditions retained; calendars not supplied.
- Duration conflicts between template and sign text remain unresolved.
- All related HOURLIMIT values are null; no default two-hour RPP limit assumed.
- Permission fields remain null. Sign classification does not establish present legal parking.
- Existing curb-supply ratios and reviewed access/highway/bridge/Wharf exclusions remain unchanged.

## Reproduce

```sh
python3 parking/src/collect_signworks.py parking/data/signworks-native
python3 parking/src/classify_signs.py \
  parking/data/dc_active_parking_signs.zip \
  parking/data/signworks-native \
  parking/data/sign-classification-v1 \
  --metadata parking/data/signworks-native/metadata-1.json
python3 -m unittest discover -s parking/tests
```

- Collector verifies returned object IDs and transfer limits; frozen manifest records timestamps, counts, and SHA-256 hashes.
- Builder verifies input hashes, unique uploaded object IDs, exact ANC subset, original field preservation, and category totals.
- Frozen audit, palette, code crosswalk, and output hashes: `reports/20261215-sign-classification-v1/`.
- Full enriched CSV/GeoJSON outputs and raw native downloads: ignored local `parking/data/`.
- Recollection can change upstream results; reproduce this run with its frozen input files and manifest.

## Four curb parking categories

- Review page: [Curb parking categories](../web/curb-parking-categories.html).
- `prohibited`: no parking, no standing, no stopping, bike-lane restrictions, sweeping, snow, or emergency restrictions; event no-parking rules included.
- `permitted_with_conditions`: paid, timed, residential-permit rules, or event payment rules with matched active signs.
- `reserved_special_use`: accessible, residents-only, government, diplomatic, designated vehicles, loading, pickup/drop-off, or bus rules.
- `unknown`: incomplete sign joins, unresolved exceptions, conflicting categories, modifier-only plaques, instructions, or rules that do not resolve parking access.
- Loading prohibited does **not** imply general parking prohibited or permitted.
- Category describes an individual native zone rule. It does **not** resolve overlapping policies or certify permission on an entire curb face.
- `parking_timing`: all week as recorded, scheduled hours, conditional schedule, or unresolved schedule.
- `current_parking_permission` and `permanently_unavailable` stay null; no timed restriction becomes a permanent exclusion.
- Native segmented and NoZone records receive explicit unknown classifications in separate outputs; not added to zone totals or treated as disjoint physical curb lengths.
- Existing access, bridge, highway, and Wharf exclusions still govern the baseline map. These categories do not override those exclusions or change ratios.

```sh
python3 parking/src/curb_parking_categories.py \
  parking/data/sign-classification-v1/classified_zones.geojson.gz \
  parking/data/curb-parking-categories-v1
python3 parking/src/render_curb_categories.py \
  parking/data/curb-parking-categories-v1/summary.json \
  parking/web/curb-parking-categories.html
```

- Full categorized CSV and GeoJSON: local ignored `parking/data/curb-parking-categories-v1/`.
- Frozen summary and hashes: `parking/reports/20261215-curb-parking-categories-v1/`.

## Parking rule map preview

- Entry point: `parking/web/curb-rule-map.html`.
- Four colors, category filter, schedule filter, rule/schedule popups.
- Native-zone evidence only; overlapping rules remain separate and are not current legal permission.
- Map display removes known restricted/review sites, excluded source curb corridors, and bridge footprints.
- Excluded source curbs use a conservative 8 m projected alignment buffer because inventories use different offsets. This can hide nearby line evidence; not a supply calculation or proof of exhaustive access coverage.
- Default: Southwest Waterfront; all-DC navigation available. Zoom in to draw lines.
- Existing ratio map remains separate and unchanged.
- Map counts are lower than the unmasked category report.

```sh
python3 parking/src/export_curb_rule_map.py . parking/web
```

- Requires the frozen category data, bridge inputs, and `20261214-bridge-exclusions` baseline in local `parking/data/`.
- Serve exported site over HTTP; gzip data uses browser DecompressionStream.

### Scheduled restrictions versus all-week prohibitions

- Map display groups now separate red all-week prohibitions, amber dashed scheduled restrictions (including rush hour), and orange dashed conditional/event restrictions.
- Four underlying rule categories remain unchanged; the map adds timing distinctions.
- Prohibitions with unresolved schedules render gray, not red.
- M Street SW example button zooms near 3rd–4th Streets and selects scheduled restrictions.
- Uploaded active sign records near this block include weekday 07:00–09:30 and 16:00–18:30 no-standing/no-parking rules.
- Separate bus-zone and anytime signs also occur nearby. This example does not establish unrestricted parking everywhere outside rush hour.
- Frozen evidence: `reports/20261215-curb-parking-categories-v1/m-street-schedule-evidence.json`.

### Combined mapped rule length

- Requested groups: permitted with conditions, scheduled restrictions (including rush hour), sweeping/snow/events, and unknown.
- Measure clipped native zone reference geometry in EPSG:26985, after the map's reviewed exclusion masks.
- Group by native block-face key, route ID, and side. Missing block-face keys use the individual zone ID; no proximity guess.
- Union geometry within each selected group and across selected categories at 0.01 m precision; sum the resulting lengths across street faces.
- Same-side overlapping rules count once; opposite sides stay separate.
- Category subtotals are each deduplicated but overlap one another. They must not be added.
- Separately report the selected geometry's overlap with all-week prohibitions or reserved uses, plus the selected length after subtracting that overlap.
- Main combined total includes that flagged overlap because the user requested the union of the four groups. Neither total certifies current legal parking.
- Native zone lines are offset reference geometry, not surveyed physical curb lengths. Unknowns remain unknown.
- Sidebar total covers all DC and stays fixed when changing map category/schedule filters. It is not the visible viewport length.
- Main parking-supply snapshot, population ratios, and what-if baseline remain unchanged.
- Frozen results: `reports/20261215-curb-parking-categories-v1/combined-lengths.json`.
- Calculation notebook: [12 — Combined rule lengths](../notebooks/12_combined_curb_rule_lengths.ipynb).

## Neighborhood totals and residents

- Same frozen planning clusters and 2020 Census residents as the existing Parking map. Named neighborhoods within a cluster share its totals.
- Use full source cluster boundaries for calculation; existing simplified display polygons for the map.
- Deduplicate each street face's selected geometry before splitting at cluster boundaries. Clip each deduplicated geometry to the polygons; sequentially subtract each polygon from the remaining geometry to avoid shared-edge double counting.
- Retain unassigned geometry separately. Neighborhood lengths plus unassigned length must reconcile to the citywide total within 0.01 m.
- Metres per 1,000 residents = combined mapped length in metres × 1,000 / residents_2020.
- Alternative measure uses selected length after removing all-week/reserved overlap, with the same population denominator.
- Zero/missing population gives a missing ratio, not zero or infinity.
- Category subtotals overlap and must not be added. Unknown rules remain included in the requested combined measure.
- Shade polygons red for less length per resident, muted blue for more. Gray means no population denominator. Street colors retain rule meanings.
- Select a neighborhood from the dropdown or click its shaded polygon for length, residents, ratio, and overlap breakdown.
- Street category/schedule filters control street evidence only; neighborhood totals remain the requested four-category union.
- Citywide metrics include geometry not assigned to a planning cluster; the separate unassigned amount is recorded in the allocation audit.
- Frozen results: `reports/20261216-neighborhood-rule-lengths/curb-rule-neighborhoods.json`.
- Notebook: [13 — Neighborhood length per resident](../notebooks/13_neighborhood_rule_lengths.ipynb).

### Dataset loading and cache consistency

- The exporter writes an immutable payload filename containing its SHA-256 prefix, plus `curb-rule-map-manifest.json`.
- The browser fetches that manifest without HTTP cache and loads its versioned payload. It validates the neighborhood schema before rendering.
- Detect gzip bytes before decompressing; accept JSON already decoded by the host/browser.
- Display actual HTTP/schema error details when loading fails.
- Regression check covers legacy URL bypass, neighborhood rates, gzip/decoded transport, and HTTP failure messages:

```sh
NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 \
  node parking/tests/curb-rule-map.browser.cjs
```

- Requires Playwright and Chrome; `CHROME_BIN` can override the local Chrome path.

## Geography selector: neighborhood, ward, ANC

- Group by **Neighborhood**, **Ward**, or **ANC**, then select an area or click its polygon.
- Neighborhood: existing 46 planning clusters; original frozen Census totals retained.
- Ward: official 2022 boundaries, 8 areas. ANC: official 2023 boundaries, 46 areas.
- Boundary sources: [Ward layer 53](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Administrative_Other_Boundaries/MapServer/53), [ANC layer 54](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Administrative_Other_Boundaries/MapServer/54).
- Population denominator: frozen 2020 Census blocks (`POP100`), assigned independently to each ward/ANC by projected representative point. Largest intersection is the documented fallback; no fallback was needed in this run.
- All 6,012 blocks assign once in each ward/ANC view. Each view accounts for 689,545 residents; no ward/ANC denominator is copied from neighborhood totals or inferred from sign labels.
- Whole-block assignment is a spatial allocation of Census counts, not a new population survey or an official updated ward/ANC population estimate.
- Each geography independently clips the same deduplicated rule geometry. Shared boundary pieces count once; unassigned geometry remains in its reconciliation audit.
- Area rate = mapped combined metres × 1,000 / that area's 2020 residents. Optional overlap-adjusted rate uses the same population.
- Geography switching updates polygons, area dropdown, population, totals, and rate together. Street-category/schedule filters continue to affect street evidence only.
- Frozen outputs and boundary hashes: `reports/20261216-ward-anc-rule-lengths/`.
- Local full population-assignment ledger: `parking/data/geographies-20261216/population-assignments.json`.

```sh
python3 parking/src/collect_geographies.py parking/data/geographies-20261216
python3 parking/src/export_curb_rule_map.py . parking/web
```

- Required local inputs and existing access masks remain unchanged.
- The loader uses manifest schema 3 with expected counts for all geography types and immutable payload names.

- Geography browser regression: `NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 node parking/tests/curb-rule-geographies.browser.cjs`.

- Selected areas filter street evidence using independent polygon-intersection memberships. Cross-boundary native zone extents can appear in both views; the numerical totals use clipped geometry and do not double-count shared pieces. ANC membership is never inferred from a ward-number prefix.

## SMDs: subdivisions within ANCs

- **SMD (sub-ANC)** geography: 345 official Single Member Districts, effective 2023.
- **Within ANC** limits the SMD list and polygons to a parent ANC; selecting ANC 6D provides 6D01–6D08.
- Filtered parent lists select an individual SMD; they do not display the citywide denominator against a parent-only map.
- Use official `ANC_ID` membership, including cross-ward identifiers such as 3/4G. Do not infer membership by a fixed-length string prefix.
- Same deduplication, boundary clipping, access masks, unknown-rule treatment, and optional prohibited/reserved overlap subtraction.
- SMD populations use the Office of Planning's [published 2020 Census totals](https://planning.dc.gov/sites/default/files/dc/sites/op/page_content/attachments/2023%20Single-Member%20Districts%20by%202020%20Census%20Population.xlsx), read without changing the workbook.
- Exact coverage: 345 population IDs match 345 polygon IDs; published populations sum to 689,545.
- Whole-block representative-point allocation differs from the published SMD total for 45 districts. It is retained only for comparison, never used as the SMD ratio denominator.
- Ward/ANC views retain their documented whole-block allocated populations; these can differ from the sum of published child SMD populations. They are different allocation methods, not current population estimates.
- Audits retain each published source cell and block-allocation difference. Missing/duplicate IDs fail the build; no default 2,000-resident denominator.
- Metres per 1,000 = clipped deduplicated SMD length × 1,000 / its published 2020 population.
- Frozen results: `reports/20261216-smd-rule-lengths/`.
- Calculation notebook: [15 — SMD totals and rates](../notebooks/15_smd_rule_lengths.ipynb).

```sh
python3 parking/src/collect_smd_inputs.py parking/data/geographies-20261216
python3 parking/src/export_curb_rule_map.py . parking/web
```

- Install `parking/requirements.txt`; the published population workbook uses an openpyxl read-only reader.
- Prior ward/ANC inputs must be present. The SMD collector adds to the existing source manifest.

- SMD browser regression: `NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 node parking/tests/curb-rule-smd.browser.cjs`.
