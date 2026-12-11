> Current map: **curb length only**. See [length calculations and layout](LENGTH.md). The quantity-based audit below is retained as historical source verification.

# Parking calculations and display

## Spatial assignment

- CRS for analysis: Maryland State Plane metres, EPSG:26985.
- Cluster key: unique nonmissing `GIS_ID`; display label: `NAME` + `NBH_NAMES`.
- License/meter: point within one cluster.
- Curb / RPP: midpoint of the longest line component.
- Census block: interior representative point; full population assigned once.
- No polygon / multiple hits: Unassigned, with reason and source ID.
- Coordinates in map payload: WGS84; simplified for display only.
- Exact original geometry: frozen source ZIP.

## Quantities

- Accept nonnegative integer counts; missing and invalid kept separately.
- Sum reported values; no imputation for missing rows.
- All-missing cluster total: unknown.
- Explicit zero: publisher reports zero; legal eligibility remains unverified.
- Spaces / 1,000 residents = `1000 × reported curb spaces / 2020 residents`.
- Missing numerator or zero population: unknown rate.
- Positive reporting (%) = `100 × positive-count curb records / curb records`.
- Also export nonmissing reporting = `100 × (positive + zero) / curb records`.
- Meter quantity never added to curb quantity.
- Address-string uniqueness: diagnostic only; no physical-facility deduplication claim.

## Display

- Cluster fill: reported spaces/1,000 residents, or positive-count reporting percentage.
- Rate bands: 0–<10, 10–<25, 25–<50, 50–<100, 100–<200, 200+.
- Reporting bands: 0–<5, 5–<10, 10–<20, 20–<40, 40–<70, 70+.
- Gray polygon: undefined rate/reporting.
- Teal line: positive reported curb count.
- Gray line: count missing or explicit zero; popup distinguishes them.
- Red point: license lead; public capacity unknown.
- Purple dashed line, optional: RPP centerline; no exact curb-side linkage or stall inference.
- Cluster selector / neighborhood-name search / accessible table / map click share one selection.
- Source links retain original object IDs.
- Unplaced licenses / outside curbs stay visible in audit text and assignment downloads.

## Robustness and pending research

- Outliers: inclusive Q3 + 1.5 × IQR among positive counts; retain flagged reports.
- Boundary sensitivity: alternative length-proportional allocation; assumes uniform stall density.
- Sensitivity values do not replace midpoint KPIs.
- Blocks touching multiple clusters flagged; no area-weighted allocation over water.
- Field sample: up to three blocks per cluster, seed 20261210, design weight N/n.
- Field visits completed: zero; no survey correction, precision/recall, or confidence interval published.
- Current vacancies, time-specific eligible supply, verified public garage capacity: unknown.

## Access-reviewed update

- Current default excludes controlled and unresolved installation segments.
- [Access method, reconciliation, evidence, and limits](ACCESS.md).
- Full cluster population is retained; remaining curb is not certified unrestricted.
