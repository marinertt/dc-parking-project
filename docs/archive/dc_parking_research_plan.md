> Historical archive. Current instructions: [project README](../../README.md) and [math notebooks](../../transit/notebooks/README.md).

# What replaces a parking space on the Southwest Waterfront?

## Question and study boundary

If the District changes the curb designation on a particular block, how often could someone arriving home at 8 p.m. still find a legal overnight space within a five-minute walk? How would the answer change on a game or concert night, and what public benefit would the new use deliver?

First save the relevant [DDOT Notice of Intent and drawing](https://dtap.ddot.dc.gov/Project/NOI). Record the notice ID, drawing revision, proposed and effective dates, affected blockfaces, hours, stall change and stated objective. The pilot rectangle is a demonstration near the Southwest Waterfront. The actual notice and treated blockfaces have yet to be identified.

Use three geographic units throughout. A **roadway block** runs between intersections. A **blockface** is one side of a street. A **Census block** is an area with a population count. Keep their IDs separate. For the resident-facing result, use walking distance from a residential entrance. A garage across a barrier may fall outside that catchment even when its straight-line distance is small.

## Run the companion notebook

1. Put the notebook in a writable directory. Use a Python 3.10+ environment with pandas, a Jupyter frontend and a Python kernel. For example, run `python -m pip install pandas jupyterlab ipykernel`, then `python -m jupyterlab dc_parking_pilot.ipynb`.
2. Set `BBOX` in longitude/latitude and run all cells. No key is needed for the DC sources. Licensed-facility records are pulled citywide. The box limits the other spatial pulls. Broaden the box for network sensitivity tests. Record the geography used for every comparison.
3. Each run creates a timestamped directory under `dc_parking_runs/`. Review `source_manifest.csv` before using results. An error means missing coverage. An OK result with zero rows means the query found no matches. The seven core extracts are saved as JSON with the selected fields, plus derived CSVs. The MAR sample and optional WMATA feed have separate status messages in the final cell. Keep the notebook, manifest, inputs and run directory together to reproduce a published result.
4. To enable the optional rail-feed check, set `WMATA_API_KEY` in the environment before launching Jupyter or place an official `rail-gtfs-static.zip` beside the notebook. For traffic surges supply `field_counts.csv` as described below. Neither optional input is required for the public-data pilot.

## Five measurements

| Question | First calculation | Independent check or extension |
|---|---|---|
| Where are garages and how large are they? | Query active parking-facility licenses across DC. Group address strings to flag possible duplicates. Search nearby certificates of occupancy for parking references. | Walk the study area and review plans for residential, federal, university and other restricted garages. Match by parcel, entrance and operator. Audit a sample across wards for missing facilities. |
| How long is a block? | Sum each polyline's consecutive vertex distances in EPSG:26985 (metres). Sum multipart paths separately. Compute street and blockface lengths separately. | Check a sample against field measurements or scaled plans. For legal curb, subtract the union of restricted intervals by side and hour. Count marked stalls directly and estimate unmarked capacity separately on each uninterrupted stretch. |
| Where do residents live? | Divide 2020 Census population by land acres. Water and zero-land blocks require separate handling. | Estimate current households building by building, then multiply by local people per occupied unit. Use recent occupancy evidence, residential-unit records and a range for lease-up. Include group quarters separately where relevant. |
| Where and when does traffic surge? | Compare event-day 15-minute directional vehicle counts with the median for the same site, direction, weekday and time on ordinary dates. Report absolute excess, percentage and number of comparison dates. | Time trips on a fixed route or count queue length by approach. Observe legal curb vacancies on the same loop. Annual average daily traffic (AADT) helps match roads for comparison. It cannot resolve a single event. |
| How connected is a block to Metro? | Model block midpoint to station entrance using a multi-source shortest-path search. Each path has distance and an assumed speed. The pilot uses street geometry as an initial proxy. | Build a pedestrian graph from sidewalks, crossings, legal access, entrances and station interiors. Compare step-free paths, independent routes and reachable destinations at 30 and 45 minutes. |

### Garage evidence

Maintain one verified facility ID and a separate entrance table. Record ownership and operating access separately. For each facility record garage versus lot, documented design stalls, current physical stalls, number eligible for overnight use, current vacancies, eligibility restrictions, monthly and overnight prices, waitlist, observation date and source. A permit may cover a conversion, an expansion, or a superseded design. Confirm the current configuration. Leave unknown values blank. Multiple license records, addresses or entrances can refer to one garage. Separately flag facilities without usable coordinates.

Request a stall-count extract from DLCP if available and ask property managers for current totals and terms. Confirm occupancy at the study hour through counts or dated operator responses. Publish an inventory coverage statement by ownership and geography, the share with verified capacity, the sum of known stalls and the number of unresolved facilities. Citywide research can begin before every restricted garage has been verified. [DC licensing category](https://dlcp.dc.gov/page/parking-facility-0) · [License records](https://maps2.dcgis.dc.gov/dcgis/rest/services/FEEDS/DCRA/MapServer/0) · [Occupancy records](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/MapServer/46)

### Street and housing evidence

Save one curb-rule row per side, start/end distance along the curb, effective dates, legal use, days and hours. Validate against signs, driveways, accessible spaces, hydrants, loading zones and the project drawing. Keep accessible or permit-only spaces in separate eligibility categories. Recompute after overlapping restrictions have been merged. [Roadway blocks](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/163) · [Blockfaces](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/164)

Use building entrances to allocate residents to frontages. Split multi-entrance buildings once, with weights summing to one. The notebook tests the link from Address Points.MAR_ID to residential-unit MAR_ID on a small sample; validate status, address coverage and unit duplicates before scaling. Unit records describe addresses, not occupancy. Check recent construction and use a plausible occupancy range. Compare the resulting building estimates with totals for their parent geographies. Publish residents per acre and households per overnight space separately. Use ACS vehicle availability only at its published geography and carry its sampling uncertainty. [2020 Census blocks](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Demographic_WebMercator/MapServer/0) · [Address points](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Location_WebMercator/MapServer/0) · [Residential units](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Property_and_Land_WebMercator/FeatureServer/68) · [ACS vehicle availability table](https://data.census.gov/table/ACSDT5Y2023.B08201)

### Event and parking observations

Use one row per site, approach direction and 15-minute interval in the optional CSV. Columns are `site,direction,timestamp,vehicles,event`. The timestamp is the **start** of a complete interval, with UTC offset. Vehicles is a nonnegative count. Event is 1 during the prespecified event window and 0 for ordinary comparison periods. Leave missing intervals out. Keep weather, construction, school holidays, event type and transit disruptions in a separate log. Multiple events on one date require one combined or explicitly distinct exposure definition. [DDOT traffic volume and collection method](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_TrafficVolume_WebMercator/MapServer/5)

For the parking outcome, collect a second table with observation night, clock time, blockface, eligibility category, legal capacity, occupied legal spaces and temporary closures. Repeat a fixed route at 8 p.m. across comparable Tuesdays and event evenings. Record observation times to quantify drift along the route. Count a night as having zero vacancies only if the entire prespecified walking catchment was observed and all eligible spaces were occupied. Report nights observed, nights full and affected versus comparison results; show uncertainty at the night level.

### Metro accessibility

Use the pilot CSV to select blocks for walking audits. Expand the network around the origin area until results stabilize. Inspect unmatched entrances, multipart roads, one-way pedestrian restrictions, disconnected paths and paths over highways or water. Audit both the short and long routes. For publication, connect residences and actual street entrances to verified paths; apply crossing waits, stairs, elevators, entrance opening hours and platform access time. Use the WMATA walking atlas as an independent check. [DC entrance points](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_Rail_Bus_WebMercator/MapServer/50) · [WMATA walking atlas](https://www.wmata.com/about/open-data-hub/pedshed-and-bikeshed-atlas.html)

For timetable reachability, choose service date, departure windows and destinations in advance. Load scheduled trips, stop times, service calendars and exceptions. Sample departures across each window; include walking, waiting and transfers. Report the median and 90th percentile across residential origins as well as the count of destinations within budget. Test redundancy by removing one crossing or elevator and recomputing. A closed link can make a destination unreachable, an outcome to report separately from additional minutes. The notebook checks the optional feed structure; these timetable and accessibility analyses require further work. [WMATA developer resources](https://www.wmata.com/about/developers.html)

## Test the policy claim

**Before implementation.** Define the primary outcome and freeze the observation plan. Match comparison blocks on housing, existing curb rules, event exposure, Metro access and baseline occupancy. Observe adjacent blocks as potential spillover areas. Choose controls beyond the plausible spillover zone. For each observation calculate the fixed-demand displacement scenario as `max(0, occupied eligible spaces − remaining eligible capacity)`. Match that shortfall against verified alternatives in the same time window and record price and walk time. This scenario assumes no change in travel or parking behavior.

**After implementation.** Repeat the same observations and compare the change on treated blocks with the change on matched controls. Plot baseline trends first. Analyze ordinary and event nights separately, investigate concurrent changes, and report sensitivity to the catchment, comparison blocks and missing observations. Collect the project's intended benefit as well, such as bus travel time or unobstructed sightlines. A stable vacancy rate, affordable alternatives with confirmed vacancies, or a substantial measured public benefit could materially change the editorial conclusion.

**For publication.** Pair a map of the exact curb change and verified alternatives with a two-row table for ordinary and event evenings. Include the denominator, date range, observed occupancy, scenario shortfall, verified vacancies, price and walking time. Label modeled values and unresolved coverage. Cite the notice and drawing revision so that readers can check the claim for their own block.

## First live pilot

The initial run returned **292 active facility-license records at 285 distinct non-null address strings citywide**. In the Southwest box it retrieved **51 parking-related permit records, 147 roadway blocks, 512 blockfaces, 69 Census blocks, 210 traffic features and two Metro entrance points**. Of the traffic features, 98 had a populated AADT value. The graph scored 137 roadway features. Both entrance points were in the Waterfront station area, which makes expanding the extent particularly important when comparing stations. In the MAR linkage test, all 25 selected address IDs with positive recorded unit counts matched unit records.

Two leads worth checking with operators are **1101 4th St SW**, whose permit text identifies 310 garage spaces, and **1100 4th St SW**, whose permit text identifies 341 parking spaces and separately lists 15 bicycle spaces. The notebook retains the original description and permit number alongside a candidate stall count for human review. A number can describe a subset of floors, a superseded permit or a planned facility. No observation of overnight availability accompanies these figures. [Certificate of Occupancy layer](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/MapServer/46)

One intersecting Census block has a positive reported population and zero land area. The notebook leaves density missing in that case. Inspect the geography before interpreting waterfront outliers. No interval traffic observations, WMATA credentials, or local rail timetable were supplied for this run.

## Updated transit scope — December 9, 2026

Prioritize unique bus routes and rail lines available near residential blocks, direct destination areas, and additional areas reachable with one transfer. Exact journey times are secondary; flag frequency and evening/weekend service limitations. Retain walking access checks to distinguish nearby service from accessible service.

The new `dc_parking_transit.py` uses only Python's standard library. Run `python dc_parking_transit.py --download --date YYYYMMDD` to refresh official WMATA bus and rail GTFS and screen the study rectangle for 19:00–21:00 pickups. The key is read from `WMATA_API_KEY` or the ignored local `.env`, never from notebook source. Feed downloads are ignored by Git; result manifests record SHA-256 hashes and feed metadata.

Initial runs for December 9 and Saturday December 12, 2026 identify C11, C55, D50 and the Green Line in this rectangle. CSVs and explanatory reports are under `transit_results/`. Direct destination stops are downstream on actual active trips with an eligible local pickup; they are not neighborhood coverage estimates. Frequency is calculated separately by stop, route and direction. A 20-minute gap flag is an analysis choice and excludes waits at the window boundaries.

Still needed for the full connectivity result: pedestrian catchments from residential origins, destination-area boundaries and overlays, feasible one-transfer routing, and additional agency feeds if regional bus coverage is included. Do not present the current rectangle screen as a five- or ten-minute walking-access result.

## Citywide blockface connectivity heatmap — December 9, 2026

The primary transit deliverable is a heatmap for all of DC, with each curb side scored by scheduled service frequency and distinct routes. It is available at `transit_connectivity/output/dc_transit_heatmap.html` and through notebook section G. The existing Southwest parking study remains available.

The initial score gives 70% weight to scheduled frequency and 30% to route diversity, with exponential walking-distance decay. It takes the strongest accessible stop per route and direction so multiple stops or rail entrances cannot inflate the result. The map has controls for service window, bus/rail mode, walking range and weighting, plus street/blockface search, route explanations and CSV export. Reference levels of 20 weighted departures/hour and 6 effective routes define a fixed 0–100 scale; these are modeling assumptions rather than validated standards.

The input has 59,605 side-specific DC curb segments. Of these, 58,501 match the modeled walking network and 1,104 have no assigned score. The graph is built from OSM pedestrian-accessible ways, with short projection connectors and bounded network searches from curb midpoints to bus stops or actual GTFS rail entrances. Connectors, crossings, barriers, conditional access, station opening hours and platform access need auditing. Do not interpret this as a step-free accessibility score or assume every curb is residential or parking-eligible.

The saved windows cover Wednesday December 9 (morning, midday and evening) and Saturday December 12 (midday and evening), 2026. Only WMATA bus and rail are included. Other operators, transfers, destination coverage, capacity, cost and reliability are not part of the score. Destination-area reach can be added as a separate dimension later. See `transit_connectivity/README.md` for the full definition, input provenance and rebuild commands.

## Blockface frontage-use estimates — December 9, 2026

The map now filters by estimated frontage use and match quality while retaining the transit-score color scale. The selected blockface displays residential, commercial, source mixed-use, other and unknown frontage percentages. Search, aggregate statistics and CSV export respect the filters.

The source is the public DC Existing Land Use parcel layer (132,202 records). Equal-length curb bins of at most 5 m are matched along outward same-side rays up to 30 m. This avoids counting an opposite-side business as residential-side frontage. Shares describe estimated curb frontage length, not property counts, floor area, occupancy or legal parking eligibility. Source mixed-use designations are retained. The mixed category can also represent a mixture of residential and commercial frontage along one curb.

The first pass classifies 26,522 curb segments as residential, 2,390 commercial, 994 mixed, 9,831 other and 19,868 unknown/varied. There are 37,752 uncertain estimates due to limited coverage, heterogeneous uses, conflicting parcels or distant matches. Unknown frontage remains in the denominator and is never silently reassigned. These estimates need spot checks, especially for public land, setbacks, corners and recent conversions. Thresholds and provenance are documented in transit_connectivity/README.md and the saved manifest.

## Housing capacity and household population layer — December 9, 2026

The map now includes recorded housing-unit and modeled household-resident views by blockface, plus a whole-Census-block view. Registered unit capacity distinguishes one-unit addresses from large apartment addresses. Rates use 2020–2024 ACS occupancy and household size. The housing count and separate unit-register count are alternatives, never added together.

The first pass retains 129,545 address records, assigns 129,453 once each to outward-facing curbs in the same Census block, and leaves 92 unmatched. Estimates cover 18,313 curb segments and 4,384 Census blocks. Unknown housing records are not zero population. Building centers can differ from actual entrances; shared physical buildings and shared-parcel capacities need verification and are flagged.

These are exploratory mixed-date household-resident estimates, not observed 2026 population or maximum legal capacity. Group quarters are excluded. The 2020 Census total and group-quarters figures appear separately as historical context. They must not be treated as a measured change against the model.

Blockface CSVs include repeated context columns for whole Census blocks; do not sum those columns once per curb. Use census_block_population.csv for one row per block. Original transit and frontage-use values are retained. Sources, assumptions, hashes, address-allocation audit and refresh commands are in transit_connectivity/README.md.

## Combined resident and transit-access map — December 9, 2026

The default map now overlays transit-access street colors on the existing modeled-resident Census-block shading. Purple fills and orange-to-teal streets use separate scales, with streets above the fills. Population counts remain fixed when transit scenarios or weights change. A fill-opacity control supports visual comparison. Both blocks and curbs are selectable; land-use filters apply to curbs and their touching whole blocks.

This view supports investigating population concentration alongside weak transit access. The purple values remain modeled resident counts per block, not residents per acre. It does not create a new combined index or automatically declare a block underserved. Existing source data, population estimates and transit-score calculations are retained.

## High-contrast map and resident-to-transit ratios — December 9, 2026

The current palette replaces the earlier purple/orange-teal styling with eight grayscale resident bands and eight high-contrast street-access bands. Streets have white casings, adjustable width and optional emphasis for weaker access or higher ratios. The legends show explicit ranges and collapse on narrow screens.

Each face now has two ratios: full adjacent Census-block residents divided by its weighted hourly departures, and the same residents divided by its 0–100 access score. The full block count is reused on connected faces rather than allocated among them. A selector chooses modeled household residents or 2020 Census total population; both ratios appear in details and each can color the map. Default-window CSVs contain both ratios for both resident sources, with statuses and repeated numerators.

Positive population divided by known zero access is unbounded; zero/zero is not applicable; missing data is unknown. No epsilon or numeric cap is used. These are comparative access indicators, not observed riders, vehicle capacity or a validated underserved designation. Repeated resident counts are not additive. Original transit, housing, population and land-use values are retained. See transit_connectivity/README.md for ranges, interpretation and refresh commands.
