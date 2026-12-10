# Public Transport calculation reference

- Parking calculations: [reported supply and neighborhood methods](../parking/docs/METHODS.md).
- Executable examples: [numbered notebooks](../transit/notebooks/README.md).
- Authoritative implementation: `transit/transit_connectivity/` and its map template.
- Statistical interpretation: notebook 06; deterministic model contrasts, not rider outcomes.

## 00 · Model overview, inputs, and units

## Model chain

- DDOT curb geometry → midpoint and curb length.
- OSM walking graph → shortest modeled distance to each boarding location.
- WMATA GTFS → eligible trips/hour by route and direction.
- Distance decay + best boarding location → frequency and effective routes.
- Normalized weighted components → 0–100 access score.
- Housing records × ACS household rate → modeled residents.
- Whole adjacent block residents ÷ face service → both ratios.
- Block count bands → population colors; ratios → street colors; connection strength → street width.

## Units and interpretation

| Quantity | Unit | Meaning |
| --- | --- | --- |
| Walking distance | metres | Modeled access path, including short snap connectors |
| Frequency F | weighted departures/hour | Directional-average scheduled service, distance-decayed |
| Route breadth R | weighted routes | Directional-average route presence, distance-decayed |
| Distinct routes | integer | Unique routes with positive scheduled service in walking range |
| Score S | points, 0–100 | Weighted normalized F and R |
| Block residents P | people, estimated or Census | Entire adjacent block; repeated on each connected face |
| P/F | people per weighted departure/hour | Comparative population/service pressure |
| P/S | people per score point | Comparative population/access pressure |

- Not unique riders or people actually served.
- Not road traffic, vehicle capacity, crowding, or a validated demand model.
- Block color is a count, not an area-normalized density.


## Provenance and uncertainty

- Saved model windows: December 9 and 12, 2026; not live arrivals.
- Schedule coverage and service calendars checked before scoring.
- Source hashes identify geometry/feed/cache versions.
- Population rates: ACS 2020–2024 five-year estimates.
- Alternative block population: 2020 Census total, including group quarters.
- Missing data ≠ zero; unknown states remain explicit.
- Downloaded inputs and generated results: excluded from Git.
- [Source links and reuse terms](../docs/SOURCES.md).
- [Notebook sequence](../transit/notebooks/README.md).


## 01 · Walking access, schedules, and transit scores

## Coordinates and walking paths

- Local metre approximation, centered near DC:
  - $x=R_e\cos(38.9^\circ)\mathrm{rad}(\lambda+77)$.
  - $y=R_e\mathrm{rad}(\phi-38.9)$.
  - $R_e=6,371,008.8$ metres.
- Curb origin: midpoint along all component lengths; not coordinate average.
- Snap midpoint and stop/entrance to permitted OSM walking edges.
- Maximum snap connector: 40 m; unmatched origins remain unknown.
- Shortest directed walking path: Dijkstra; includes connector/edge offsets.
- Maximum path: 720 m = 10 minutes at 1.2 m/s.
- Respect pedestrian direction/access restrictions; graph is an approximation.
- Rail: station entrances; no silent underground-centroid substitution.
- Implementation: `build_heatmap.xy`, `mid_along`, `walk_graph`, `connections`.


## Scheduled departures

- Active service: weekly calendar + date exceptions.
- Eligible trips: pickup allowed; departure in half-open window $[t_0,t_1)$.
- Deduplicate trip IDs at each route/direction boarding location.
- Departures/hour: $f_{lrd}=N_{lrd}/((t_1-t_0)/3600)$.
- Same station service copied to entrances; later maximum prevents entrance double counting.
- GTFS `frequencies.txt`: currently rejected; expand headways into departures first.

## Walking decay and duplicate-stop control

- $a_l=\exp(-d_l/360)$ within selected walk limit.
- Best route/direction frequency: $b_{rd}=\max_l(f_{lrd}a_l)$.
- Best route/direction presence: $q_{rd}=\max_l(a_l)$ for positive service.
- Maxima may come from different boarding locations.
- Multiple nearby stops on the same route/direction do not add repeated service.
- $D_r$: route's direction count in the cached local service inventory, across modeled windows.
- $F=\sum_{r,d}b_{rd}/D_r$.
- $R=\sum_{r,d}q_{rd}/D_r$.
- Missing/inactive directions contribute zero through that denominator.

## Access score

- $A=\min(F/20,1)$; $B=\min(R/6,1)$.
- $S=100[wA+(1-w)B]$; default $w=0.7$.
- Distinct routes: count of unique active route IDs, without decay.
- Score caps affect S; underlying F and R remain uncapped.
- Bus-only / rail-only: filter boarding locations before aggregation.


## 02 · Housing units, residents, and block associations

## Units and demographic rate

- Housing records: `ADDRESS_TYPE=ADDRESS`; deduplicate by MAR_ID.
- Duplicate tie-break: latest edit date, then OBJECTID.
- Units: positive `HOUSING_UNIT_COUNT`; otherwise positive `RESIDENTIAL_UNIT_COUNT`; otherwise unknown.
- ACS values:
  - $H$: all housing units, B25002 E001.
  - $O$: occupied units, B25002 E002.
  - $P_h$: household population, B25008 E001.
- Occupancy rate $o=O/H$.
- People per occupied unit $q=P_h/O$.
- People per recorded unit $r=o q=P_h/H$.
- Address estimate $\widehat P_i=U_i r_{g(i)}$.
- Supported rate hierarchy: block group → tract → DC county.
- Reject missing/nonpositive H, O, P_h and O>H; do not force zero residents.
- Retain ACS margins of error and coverage flags; no fabricated independent-error interval.


## Address-to-curb allocation

- Project addresses and curbs into local metres.
- Select curbs in the address's Census block; 0.5 m buffer tolerance.
- Prefer recorded street route ID within 120 m.
- Fallback: nearest eligible curb within 60 m.
- Require outward curb side; 1 m side tolerance.
- Deterministic tie-break: same street → distance → face index.
- Each matched address assigned once; unmatched addresses remain unassigned.
- Face estimate: sum of supported address estimates allocated to that face.
- Whole-block estimate: sum of supported address estimates in the block, including addresses not assigned to curbs.
- Missing all supported records → unknown, not zero.
- Partial data → supported sum plus explicit missing-unit/rate flags.
- Unit-rate coverage: $100\sum U_{\mathrm{modeled}}/\sum U_{\mathrm{known}}$.
- Optional linear density: $100\widehat P_{\mathrm{face}}/L_{\mathrm{face}}$ residents/100 m.

## Block association for ratios

- Matched housing: block with largest assigned housing-unit total.
- No matched housing: outward 3 m offset from curb midpoint; spatial block context.
- Ratios use the **full context block population**, not the allocated face estimate.
- Modeled household residents exclude group quarters.
- Census 2020 total includes group quarters; dates and definitions differ.


## 03 · Parcel frontage and land-use classification

## Side-specific parcel sampling

- Curb component length $L$; sample count $n=\lceil L/5\rceil$.
- Sample positions $(k+0.5)L/n$; each represents $L/n$ metres.
- Unit tangent from ±0.25 m local offsets.
- Outward normal: left $(-t_y,t_x)$; right opposite sign.
- Cast ray from 0.25 m to 30 m outward.
- First intersecting parcel wins; deterministic OBJECTID tie-break.
- Different uses within 0.25 m of first parcel → conflicting / unknown.
- Weight each sample by represented curb length.
- Category share: $100 L_c/\sum_c L_c$.
- Round to tenths with largest remainders; shares sum to exactly 100%.

## Classification rules, in order

- Known coverage <70% → unknown / uncertain.
- Mixed ≥20%, or residential ≥20% and commercial ≥20% → mixed.
- Residential ≥70% → residential.
- Commercial ≥70% → commercial.
- Other ≥70% → other.
- Otherwise → unknown / no dominant use.
- Uncertainty flags:
  - Coverage 70–85%.
  - Conflicting length >5%.
  - Length with parcel >20 m away >20%.
  - No dominant category or usable geometry.
- Parcel classification ≠ occupied building, ground-floor business, or verified frontage.


## 04 · Whole-block ratios, zero service, and filters

## Ratios for each street face

- $P$: full adjacent block residents; modeled or 2020 Census total.
- $F$: that face's weighted departures/hour.
- $S$: that face's 0–100 access score.
- Frequency ratio $Q_F=P/F$.
- Score ratio $Q_S=P/S$.
- Higher values: more residents relative to modeled service.
- Both sides may have different F/S while repeating the same P.
- Numerators are not allocated riders; do not add repeated block counts.

| Numerator / denominator | Result | Status |
| --- | --- | --- |
| Known P, positive denominator | finite quotient | finite |
| Positive P, zero denominator | unbounded | no_service |
| Zero / zero | undefined | not_applicable |
| Missing P, denominator, or walking origin | unknown | unknown |
| Zero / positive denominator | zero | finite |

- No epsilon denominator; no invented cap for unbounded values.
- Full internal precision for ratios; display/export rounding is separate.

## Map filter rules

- Optional bounds: minimum ≤ calculated ratio ≤ maximum; endpoints included.
- Both blank: show all streets, including no-service and missing-ratio streets.
- One bound: apply only that limit to calculated numeric ratios.
- A range excludes streets without a calculated numeric ratio.
- No ratio status selector; no-service and missing cases remain labeled on the unfiltered map.
- Active ratio filters combine with land use / quality filters.
- Recompute after window, transport mode, walk distance, score weight, or population-source changes.
- Block shading/statistics: whole blocks touched by visible faces; no resident prorating.
- Export/search follow visible-face selection.


## 05 · Color bands, street widths, and exports

## Population colors

- Whole-block cuts: 50, 100, 250, 500, 1,000, 2,000, 4,000 residents.
- Bin index: number of cut points ≤ value; lower bound inclusive.
- Eight colors: pale buff → teal → royal blue.
- Unknown population: separate gray; never a zero-population bin.
- Opacity: adjustable; default 65%.
- Optional allocated-face cuts: 5, 10, 25, 50, 100, 250, 500 residents.
- Optional housing-unit cuts: 1, 5, 10, 25, 50, 100, 250 units.

## Street colors

- Default: residents / weighted departure/hour.
- Ratio-frequency cuts: 25, 50, 100, 250, 500, 1,000, 2,500.
- Ratio-score cuts: 1, 2, 5, 10, 25, 50, 100.
- Connection-strength cuts: 10, 20, 30, 45, 60, 75, 90 score points.
- Muted gray-blue/purple → red as selected metric increases.
- Positive population / zero service: red dashes.
- Unknown / not applicable: gray dashes.
- Fixed descriptive bands; not quantiles, calibrated risk classes, or significance thresholds.

## Street widths

- Selected value $v$ → normalized width input $z$:
  - Combined score: $z=\mathrm{clip}(v/100,0,1)$.
  - Frequency: $z=v/(v+10)$.
  - Effective routes: $z=v/(v+3)$.
  - Distinct routes: $z=v/(v+4)$.
- Stroke width $W=m[0.55+(W_{max}-0.55)z^{0.8}]$ pixels.
- $m$: user multiplier; default 1.25.
- $W_{max}$: 3.2 (<zoom13), 5 (13–14), 9 (15–16), 14 (17+).
- More connections → thicker; no inverse ratio-based width.
- Width is nonlinear for legibility, not a vehicle-volume scale.
- Color and width can represent different selected quantities; read both controls.
- White casing improves separation from block fills.

## Exports and totals

- Live CSV: visible faces; selected resident basis; both ratios and statuses.
- Default scenario CSVs: both resident bases; both ratios.
- Unknown/unbounded values: blank numeric field plus explicit status.
- Block totals: each visible block counted once; partial-face selection still includes whole-block residents.
- Mean street score: arithmetic mean over visible modeled faces; notebook statistics use curb-length weights explicitly.
