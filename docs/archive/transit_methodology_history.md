> Historical archive. Current instructions: [project README](../../README.md) and [math notebooks](../../transit/notebooks/README.md).

# DC transit connectivity by blockface

Double-click `Open Transit Map.command` in the project root. It starts a loopback-only local viewer and opens the map in your browser. Keep its Terminal window open while viewing; Control-C stops it. Alternatively run `python3 transit_connectivity/serve_heatmap.py` from the project root.

The map, calculations, walking distances and schedule data are embedded locally. The optional OpenStreetMap street basemap needs internet access and an HTTP viewer so browser requests include the Referer required by the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/). Opening `output/dc_transit_heatmap.html` directly as a file automatically disables online tiles; the heatmap still works. No API key is embedded in the page. The local viewer serves only the output folder, never the project root or `.env`.

Select a service window, transport mode, walking limit and frequency weight. Select either side of a street to see the score and its contributing routes. Search by block name or blockface ID. Download current scores as CSV, including any control changes.

## Combined population and transit view (default)

The map now opens in **Residents + transit streets**. Eight grayscale Census-block bands show resident counts; eight high-contrast street bands show transit access. Red streets indicate weaker access and blue streets stronger access. White casings separate street colors from the block fills. Optional width emphasis makes weaker-access streets thicker. Blocks and streets have separate, explicitly labeled ranges; the legend can be collapsed and starts collapsed on narrow screens. Darker blocks beside red streets identify places worth investigating.

Population fills stay fixed when the service window, bus/rail mode, walking limit or route/frequency weights change. Those controls update only the transit-access streets. **Block shading opacity** adjusts the grayscale fill without changing either dataset. Street details include the existing transit and residential-intensity figures; clicking a block interior opens whole-block population context. Streets render above the fills and remain selectable. The standalone population and transit views remain available in **Map measure**.

Frontage-use and match-quality filters select the visible curbs and the whole Census blocks touching those curbs. A whole block's residents are counted once in the combined summary, not once per street. The combined CSV contains curb-level transit/population values plus explicitly named whole-block context columns; do not sum repeated context columns by curb.

The block scale is **residents per block**, preserving the existing population view. It is not normalized to residents per acre, and large blocks can contain more people without having higher per-area density. Street colors describe modeled walking access to nearby WMATA service, not the path of a bus route or proof that service is adequate/inadequate. This is a visual comparison of two measures, not a new combined policy score or an automatic underserved designation.

Use **Frontage land use** to show residential, commercial/business, mixed-use or mixed frontage, other uses, unknown/varied, or residential plus mixed-use segments. **Land-use match quality** can include all estimates, higher-coverage estimates, or uncertain estimates only. The selected filters apply to the visible map, search results, summary statistics and CSV export. The transit score formula and color scale remain unchanged.

Each selected curb shows estimated frontage percentages, known-use coverage, number of parcel matches and reasons for uncertainty. All five saved CSVs include land-use category, confidence, coverage, percentages and flags.

## Two resident-to-transit ratios per blockface

Both ratios use the **full population of the adjacent Census block** as their numerator, repeated for every connected blockface. They do not use the population allocated to that individual face, divide the block's residents among its sides, or add populations from unrelated neighboring blocks. The existing `context_census_block` association identifies the source block (dominant housing-weighted block for faces with address matches, otherwise the curb-side spatial context). Ratios are unknown when that association or its selected population is missing.

- **Residents per weighted departure/hour:** whole-block residents divided by the face's distance-weighted, direction-averaged hourly departure rate.
- **Residents per access-score point:** the same residents divided by the face's 0–100 access score.

Both values appear in each curb's detail panel. `Map measure` can color streets by either ratio over the resident block shading. In ratio views, blue means a smaller ratio and red a larger one; optional line width also increases for larger ratios. These are comparative access indicators, not observed rider demand, vehicle loads, transport capacity, or a validated underserved designation. The departure-rate ratio is independent of the route/frequency balance slider; the score ratio changes with that balance.

`Whole-block resident source` selects **modeled household residents** or the **2020 Census total population**. The selected source is used consistently for ratio numerators and background block shading in the combined/ratio views. These sources have different dates and coverage: modeled household residents exclude group quarters, while the Census total includes them. The standalone explicitly modeled-population views continue to use the modeled estimate.

Zero and missing denominators are kept separate:

- Positive residents / known zero access: `no_service`, mathematically unbounded; magenta dashed streets, empty numeric CSV field.
- Zero residents / zero access: `not_applicable`, not reported as zero or infinity.
- Missing resident data or an unmatched transit origin: `unknown`, gray dashed streets.
- Zero residents / positive access: finite zero.
- Small positive denominators retain their actual ratio; no epsilon, artificial cap, or replacement by 1 is used.

Resident numerators repeat across connected faces and **must not be summed across faces**. The ratio is a face-specific comparison against a shared block count, not an allocation or an additive population measure.

### Styling and fixed ranges

Block resident cut points: **50, 100, 250, 500, 1,000, 2,000, 4,000** (eight bands, final band open-ended). Transit-score cut points: **10, 20, 30, 40, 55, 70, 85**. Residents per weighted departure/hour cut points: **25, 50, 100, 250, 500, 1,000, 2,500**. Residents per score point cut points: **1, 2, 5, 10, 25, 50, 100**. These are explicit visualization choices, not policy thresholds or measured adequacy standards.

The street-width slider scales line size. With emphasis enabled, weaker access in the combined view and larger ratios in ratio views draw thicker. Width is bounded for readability; this visual size limit does not cap the numeric ratio. Eight labeled ranges and line style distinguish finite ratios, zero-service cases and unknown data. The renderer uses the existing pinned Leaflet canvas with white casings, with no extra map-tile requests.

### CSV output and reproduction

Every default-window score CSV now includes **both ratios for both resident sources**, with separate status columns and the repeated whole-block numerator. The live map CSV includes both ratios for the currently selected resident source and records its basis. The frequency and score denominators use full internal precision; existing displayed/exported score fields retain their previous rounding.

The numeric fields for `no_service`, `unknown` and `not_applicable` are empty. Read the status column to distinguish them. Do not convert empty values to zero. `transit_ratios.py` implements the same status rules as the browser, with tests for shared numerators, zero service, missing data and small positive denominators.

After changing only the map template or ratio code, regenerate from the current access/population cache with:

```sh
python transit_connectivity/refresh_ratios.py
```

This refreshes the map, five window-specific CSVs and ratio provenance without redownloading sources or rebuilding walking access. Model estimates, population sources, frontage classifications and the original transit-score calculations are retained.

## Housing and population layers

The **Map measure** selector offers:

- Residents + transit streets (combined default).
- Whole-block residents per weighted departure/hour, shown on streets.
- Whole-block residents per transit-score point, shown on streets.
- Transit connectivity (the existing scheduled-service score).
- Modeled household residents per blockface.
- Recorded housing units per blockface.
- Modeled household residents per whole Census block.

Population and housing views use a separate eight-band grayscale quantitative scale. Service-window, transport-mode and walking controls are disabled while viewing these housing-based measures because those controls do not change residential population. Frontage-use and match-quality filters still apply. In Census-block mode they select whole blocks touching qualifying curbs; they do not proportionally reduce a whole block's residents.

Select a curb to inspect estimated household residents, recorded units, one-unit versus multi-unit address counts, the largest matched address and estimated residents per 100 m. Open **Census block context** to compare with the 2020 Census total population and housing-unit counts, or select **View whole Census block**. A Census block is a geographic area with multiple curbs. It is not interchangeable with a roadway block or a blockface.

### Population model

The model uses active, building-associated MAR records marked residential or mixed-use. It excludes PLACE records, de-duplicates by MAR_ID and reads `HOUSING_UNIT_COUNT`; the unit-register count is a fallback when a positive housing count is unavailable. These fields are alternatives, never added together. In particular, a one-home address can correctly have a housing count of 1 and a residential-unit-table count of 0. Missing or zero usable counts are left unknown rather than assigning one resident or one dwelling by default.

Each address is spatially assigned to a Census block. A same-street, outward-facing curb in the same Census block is preferred within 120 m of the address point. A nearest eligible curb within 60 m is a flagged fallback. Curbs are treated component by component; opposite-side matches are rejected. A 0.5 m Census-boundary tolerance handles geometry rounding. A housing address and its recorded capacity can be assigned to **at most one** curb. Unmatched addresses remain in the audit and are not spread over arbitrary nearby curbs.

MAR address points often represent building centers rather than verified entrances. Apartment complexes and physical buildings can also have multiple MAR addresses. The model does not claim to have resolved every physical-building duplicate: multiple multi-unit records sharing a parcel are retained but flagged for capacity review. Collapsing an entire parcel to one building would incorrectly remove distinct buildings in garden-apartment complexes. Recorded housing units are administrative records, not a verified occupancy survey or legal capacity limit.

```
ACS occupancy share = occupied housing units / total housing units
ACS people per occupied unit = household population / occupied housing units

modeled household residents = recorded housing units
                            × ACS occupancy share
                            × ACS people per occupied unit

Equivalent: recorded housing units × ACS household population / ACS total units
```

Rates come from the **2020–2024 ACS five-year** tables B25002 (housing occupancy) and B25008 (population in occupied housing units). Use the address's block-group rate when supported, otherwise its tract, then county, with the broader geography flagged. Missing, suppressed, zero-occupied or inconsistent reference areas do not force a current home to zero population; a supported broader rate is used instead. Census sentinel values are not treated as real estimates or margins of error. The source margins of error are retained in the cached rate metadata and large relative uncertainty is flagged. This implementation does not fabricate a blockface confidence interval from correlated ACS ratios.

Townhouses and apartments therefore contribute according to recorded units: at the same local rate, an address with 100 units receives 100 times the housing-based estimate of an address with one unit. Household size is still an area average, not a building-specific bedroom/occupancy model.

The housing snapshot was downloaded **December 9, 2026**. Combining that registered capacity with ACS 2020–2024 average occupancy and household size is a mixed-date model, **not observed 2026 population**. It is not normalized to a current DC population estimate. New construction, lease-up, demolition, registry errors, duplicated physical buildings and differences in household sizes can affect results. Treat these as exploratory household-resident estimates requiring spot checks, particularly for large developments.

### Population coverage and geography

The first pass retains 129,545 unique housing-address records after excluding 67 PLACE records. Of these, 129,453 are assigned to curbs and 92 remain unassigned. The model has estimates for **18,313 of 59,605 curb segments** and **4,384 of 6,012 Census blocks**. A curb with no matched housing record remains unknown; this is not evidence that no one lives there.

Whole-block estimates use all modeled housing addresses geographically inside that Census block, including those that could not be assigned to a curb. Consequently the sum over modeled curbs can be lower than the sum over modeled Census blocks. Address-level capacity and estimate conservation are checked; they do not imply the administrative housing inventory is complete or physically de-duplicated.

The **2020 Census population** is retained as a historical baseline, with group-quarters population separately identified. The household model excludes dorms, nursing homes, correctional facilities and other group quarters. Do not add a 2020 group-quarters count to the current-housing/ACS estimate and call the result current population.

Exports of blockfaces include explicitly named `context_...` whole-block columns. Those context values repeat on curbs in the same area: **do not sum them by curb**. Use `census_block_population.csv` or the Census-block map export for one row per block. Blockface resident estimates themselves allocate each matched MAR record once and can be aggregated subject to the stated coverage limits.

### Refreshing population data

The Census API currently asks for an API key, so the downloader uses official public ACS table-based summary files instead. No Census API key is needed. National B25002/B25008 input tables are retained alongside compact DC block-group/tract/county subsets, source URLs and SHA-256 hashes.

In the Python environment containing the geometry dependencies:

```sh
python transit_connectivity/download_population.py
python transit_connectivity/model_population.py
python transit_connectivity/refresh_population_map.py
```

The first two steps refresh housing points, Census boundaries, ACS rates and the population cache. The third applies the cache to the existing map without recomputing transit access. Full map builds also attach this cache and reject mismatched blockface IDs, geometry provenance or changed population inputs. The preprocessing uses the same Shapely/NumPy dependency as land-use classification; the viewer and cached map builds still use only the Python standard library.

`inputs/population_address_audit.csv` records one row per retained MAR address, its unit source, matched Census block/curb, model estimate and matching flags. It supports capacity and mass-balance audits. No private resident identities or household membership are inferred or included.

## Estimated frontage classification

The classification uses DC's [Existing Land Use parcel layer](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Planning_Landuse_and_Zoning_WebMercator/MapServer/4), downloaded December 9, 2026, with 132,202 source records. It represents recorded parcel use, not a storefront inventory or current building occupancy.

Each component of a curb segment is split into equal-length bins no longer than 5 m. The local tangent and source Left/Right designation define an outward normal. A ray starts 0.25 m outside the curb and searches up to 30 m on that side; the first intersected parcel supplies the sample's use. The sample is weighted by its bin length. Parcels across the street are not substituted when the outward ray has no match. Rings/holes and multipart polygons are retained. Invalid source polygons are repaired, with counts reported in the manifest.

Overlapping parcels with different use categories at effectively the same first intersection (within 0.25 m) produce an unknown sample. Unknown or missing frontage remains in the percentage denominator. Percentages use largest-remainder rounding to tenths and sum to 100%. They are **estimated frontage shares**, not surveyed property-line measurements or floor-area shares.

Classification rules use total curb frontage:

- At least 70% must have known use for a category to be assigned.
- Mixed-use / mixed frontage takes precedence if at least 20% fronts source-designated mixed-use parcels, or residential and commercial each account for at least 20%.
- Otherwise residential, commercial or other requires at least 70% of the total frontage.
- Remaining cases are unknown/varied. A heterogeneous mix of noncommercial uses is not automatically called residential/commercial mixed-use.
- Other combines institutional, industrial, religious, recreational, vacant and source-designated other uses. Source-designated mixed parcels are never reassigned to residential or commercial solely to force a dominant category.

An estimate is uncertain when known frontage is under 85%, no category dominates, more than 5% has conflicting uses, or more than 20% of frontage matches a parcel over 20 m away. Higher coverage means the matching rules have stronger coverage, not field-verified accuracy. Setbacks, public land omissions, corner parcels, source recency and the curb-direction assumption can still affect results. The outward-normal convention was checked against opposite-side geometry on a systematic sample of 2,981 paired curbs; all sampled normals pointed away from the opposite curb. This does not establish ground-floor use, building entrances or legal parking eligibility.

Raw inputs, classifications, thresholds, parcel source hash and blockface hash are retained under `inputs/`. The map manifest includes classification metadata. Refreshing an unrelated blockface snapshot requires rerunning classification; mismatched IDs or hashes are rejected rather than silently joined.

## Current coverage

- 59,605 official DC curb segments, using their existing side-specific geometry.
- 58,501 segments matched to the modeled walking network; 1,104 unmatched segments have no assigned score.
- WMATA bus and rail, with actual GTFS rail entrance locations. Other transit operators are not included.
- Wednesday December 9, 2026: 7–9 am, noon–2 pm and 7–9 pm.
- Saturday December 12, 2026: noon–2 pm and 7–9 pm.
- Scheduled service, including service calendars and date exceptions. This is not observed reliability.

## Score definition

The defaults emphasize frequency (70%) and number of routes (30%). Walking distance reduces both contributions. The controls let you change the balance and the maximum walking range (3–10 minutes).

For each blockface, route and direction, choose the accessible stop/entrance with the largest distance-weighted scheduled frequency. Choose the largest walking weight separately for the route-count component. These choices may be different stops. Do not add successive stops on the same route or repeated entrances to the same rail station.

```
walking_weight = exp(-walking_distance_metres / 360)
directional_frequency = scheduled_boardings_in_window / window_hours

F = sum over routes of mean across directions(
        max over accessible stops(directional_frequency * walking_weight))
R = sum over routes of mean across directions(
        max over accessible stops with service(walking_weight))

score = 100 * [0.70 * min(F / 20, 1) + 0.30 * min(R / 6, 1)]
```

Directions are those represented for that route in the local schedule data across the selected windows. An inaccessible or unserved direction contributes zero. A route is still counted once in the raw distinct-route total even if both directions are accessible. Rail lines count as routes. Each scheduled vehicle departure has equal weight, with no extra rail multiplier or capacity assumption.

The references of 20 weighted departures/hour and 6 effective routes are adjustable in the Python scoring function and map template. They are initial modeling assumptions, not validated standards. The scale is fixed across windows so scores remain comparable; it does not rescale the best block in every window to 100. This index measures nearby service availability, not the geographic reach of its destinations.

## Walking model and data quality

The analysis uses the along-geometry midpoint of each curb segment and projects it to an eligible OpenStreetMap walking segment within 40 m. Bus stops and actual rail entrances are projected the same way. A bounded shortest-path search measures access to boarding locations, including the two projection connectors. At the same walking edge, the direct along-edge path is also considered. Explicit pedestrian one-way restrictions are respected. Walking speed is 1.2 m/s, with a maximum precomputed range of 720 m.

The OSM graph excludes explicitly prohibited/private pedestrian access, nonwalking roads such as motorways and trunks, indoor routes and area polygons. It uses mapped sidewalks/paths and eligible street centerlines. This is a screening model, not an audited pedestrian router. Projection connectors can cross unmapped barriers or attach to an incorrect nearby path, especially near grade-separated infrastructure. Unmapped crossings, conditional restrictions, signal waits, entrance opening hours and platform access are not validated. Stairs may be included; this is not a wheelchair accessibility score. Distances use a local equirectangular projection appropriate for screening within DC.

An unmatched midpoint is **missing data**, not zero access. A matched segment with score zero has no included service within the selected range and time window according to this model. Small graph components and incomplete OSM mapping can also reduce modeled access. Four boarding locations in the surrounding data did not match the walking graph; they are listed in the manifest.

DC's source layer defines blockfaces as unbroken curb sections. It includes alleys, service streets and segments that are not residential or parking-eligible. Street names/address ranges are joined by route ID **and linear-measure overlap**, since a route ID can span several blocks. Segments without a matching roadway block retain their stable blockface ID and an unnamed label; do not infer an address from an unrelated part of the street.

No transfers, destination diversity, capacity, fares, service reliability, occupancy, return journeys or other agency services enter the score. These can be added as separately named dimensions later.

## Files and reproduction

The `output/` folder contains the interactive map, five default-score CSVs, a compressed audit dataset and a manifest with feed metadata and input hashes. Generated output and raw inputs are ignored by Git because of their size. Keep them locally with the source to reproduce a result.

From the project root, using Python 3.10 or newer. Viewing, rebuilding from cached classifications and refreshing the map outputs use the standard library. **Recomputing parcel-frontage classifications requires Shapely 2.1+ and NumPy**, installed in your chosen Python environment:

```sh
# Refresh bus and rail feeds using the project's ignored .env configuration.
python dc_parking_transit.py --download --date 20261209

# Refresh public curb geometry and the surrounding OSM walking network.
python transit_connectivity/download_inputs.py

# Refresh roadway labels and the pinned Leaflet assets/license.
python transit_connectivity/download_extras.py

# Refresh parcel use and recompute frontage estimates after changing either source.
python -m pip install -r transit_connectivity/requirements-landuse.txt
python transit_connectivity/download_landuse.py
python transit_connectivity/classify_landuse.py

# Refresh the independent housing and population cache.
python transit_connectivity/download_population.py
python transit_connectivity/model_population.py

# Rebuild with dates covered by BOTH feeds.
python transit_connectivity/build_heatmap.py --project . --weekday 20261209 --saturday 20261212

# Or apply new classifications to existing transit access without a network rebuild.
python transit_connectivity/refresh_landuse_map.py

# Check duplicate-stop handling, distance decay, directional access and labels.
python -m unittest discover -s transit_connectivity -p 'test_*.py'
```

Change the two service dates when refreshing to newer feeds. The builder refuses dates outside the feed's stated coverage, requires active service and rejects unexpanded frequency-based trips rather than silently undercounting them. The currently downloaded rail feed ends December 18, 2026. The notebook's optional section G opens the existing map; it does not redownload data or expose the key.

The public download queries cover the District and a walking buffer beyond its borders. Regional stops outside DC can contribute when they are within walking range of a DC blockface. API credentials remain in the project's ignored local `.env` and are not used by the heatmap builder.

## Sources and licenses

- [DDOT blockface geometry](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/164)
- [DDOT roadway block labels and measures](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/163)
- [DC Existing Land Use parcels](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Planning_Landuse_and_Zoning_WebMercator/MapServer/4)
- [DC MAR address housing-unit counts](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Location_WebMercator/MapServer/0)
- [2020 Census blocks, housing, population and group quarters](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Demographic_WebMercator/MapServer/0)
- [Official ACS table-based summary files](https://www.census.gov/programs-surveys/acs/data/summary-file.html), tables B25002 and B25008, 2020–2024 five-year estimates
- [WMATA developer resources and data terms](https://www.wmata.com/about/developers.html)
- [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright), via the [public Overpass API](https://overpass-api.de/)
- [Leaflet 1.9.4](https://leafletjs.com/), BSD 2-Clause; included license at `assets/LEAFLET-LICENSE.txt`

The OSM-derived graph and access distances are based on ODbL data. Retain attribution and applicable ODbL obligations when distributing this derived data. The input download script and saved snapshot manifest identify the source area, query and timestamp.


## Street widths, ratio filters, and statistical comparison (December 2026)

The current map uses neutral navy streets: thicker means stronger connections. Choose combined score, weighted departures/hour, effective routes, or distinct routes under Street thickness represents. Smooth width scaling uses score/100, F/(F+10), effective routes/(routes+3), or distinct routes/(routes+4), raised to 0.8, with zoom-dependent width limits and a user multiplier. Gray dashed streets have unmatched walking origins. This supersedes earlier colored-street and weak-service width descriptions above.

Both whole-block resident ratios are now available as filters, with inclusive minimum/maximum bounds and status choices. A blank maximum includes positive-population/zero-service ratios when finite + unbounded is selected. A finite maximum excludes these unbounded cases. Unknown and 0/0 cases have their own status option. Filters update with the resident source, service window, walk, transport mode and score weight; visible streets, touching blocks, search and CSV exports follow the active filters. Repeated whole-block populations are never additive across blockfaces.

Run the new root notebook `transit_frequency_routes_analysis.ipynb` for exact component comparisons, curb-length-weighted effect sizes, spatial cluster resampling, exploratory sign-flip tests with Holm correction, grid sensitivity and ranking sensitivity. All nine cells are executed. Results are conditional on the cached schedule model; there is no independent rider outcome. Across windows, component Spearman correlation is 0.953–0.968. Switching 70/30 to 50/50 changes scores by 0.95–1.68 points on average. Primary exploratory Holm-adjusted p-values are 0.001; geographic dependence and the deterministic inventory limit their interpretation.


### Updated population and street palettes
Population bands now progress from pale buff through teal to royal blue. The default street color is whole adjacent-block residents per weighted bus/rail departure per hour: muted blue-purple for lower ratios, red for higher ratios, red dashes for positive population with zero service, and gray dashes for unknown/not-applicable. This is a population-to-service pressure proxy, not measured traffic, ridership, or unique people actually served. Street color can also show residents per score point or connection strength; thickness continues to show the selected connectivity metric. Both ratio filters remain independent of color.
