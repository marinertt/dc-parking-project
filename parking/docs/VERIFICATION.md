> Current map: [mapped curb length](LENGTH.md). The original quantity audit below remains valid source evidence but is no longer the default comparison.

# Source and calculation verification · December 10, 2026

## Status

- **Reproduced:** source counts, quantity totals, assignment ledger, neighborhood ratios.
- **Not field-verified:** physical stall counts, public access, current operation, vacancies.
- Snapshot: `20261210-source-audit`.
- [Machine-readable verification](../reports/20261210-source-audit/verification.json).
- Fresh download interval and source hashes: public manifest.
- Reconciled initial counts, all object IDs, each batch, unique final IDs, and final source ID sets.
- Live attribute changes during extraction remain possible even when IDs match.

| Source | Rows | Verified computation / issue |
| --- | ---: | --- |
| Planning clusters | 46 | Unique stable GIS_IDs; labels checked |
| Active facility licenses | 300 | 293 distinct normalized address strings; 289 mapped, 11 unresolved MAR points |
| Parking curbs | 20,959 | 1,726 positive; 19,233 missing; no zero/invalid values in this extract |
| Reported curb quantity | 16,984 | Sum of positive publisher counts; not verified physical supply |
| Meter assets | 4,472 | 4,322 positive, 76 zero, 74 missing; 14,489 reported spaces; separate from curbs |
| Census blocks | 6,012 | All assigned once; 689,545 residents |
| RPP centerlines | 5,827 | 5,826 assigned; one boundary tie; no capacity inference |

- Independent population benchmark: [US Census 2020 Table 2](https://www2.census.gov/programs-surveys/decennial/2020/data/apportionment/apportionment-2020-table02.pdf).
- Count reporting: **1,726 / 20,959 = 8.235%** (8.2% displayed).
- Six curb records outside cluster polygons; retained, not discarded.
- Original preview omitted the Unassigned group; its mapped totals differ from city source totals for records, not known curb-space sums.

- Original preview comparison: all 46 clusters × 13 numeric fields reproduce within original display rounding; [comparison file](../reports/20261210-source-audit/imported_preview_comparison.json).

## Southwest check

- Cluster 9: Southwest Employment Area, Southwest/Waterfront, Fort McNair, Buzzard Point.
- 495 curb records; 115 positive; 380 missing.
- 1,779 reported spaces; 16,354 residents (2020).
- `1000 × 1779 / 16354 = 108.7807` reported spaces per 1,000 residents.
- 19 license leads; public off-street capacity unknown.
- Six 1200/1300/1400 Fourth Street SW curb faces have missing counts.
- RPP centerline evidence does not fill those counts or establish current sign permissions.

## Review flags

- Positive-count median: 8 spaces.
- Upper outlier fence: 22.5; 85 records flagged; maximum 393.
- Outliers retained as reported, never silently removed.
- 1,614 curbs intersect positive lengths in multiple clusters.
- 1,317 Census blocks touch multiple clusters; this includes boundary contact, not necessarily substantive splits.
- Largest change in the alternative length-allocation exercise: about −55 reported spaces in Cluster 5.
- 138 independent Census blocks selected for a future field pilot; **none visited**.

## Still needing verification

- 11 unresolved license address points; facility deduplication and access classes.
- Publisher meaning / physical scope of curb counts and large outliers.
- Time-specific signage, closures, loading, driveways, and eligible curb length.
- Public vs reserved garage allocations; imported permit/operator capacity claims remain unconfirmed leads.
- Field occupancy / vacancies; no live availability claim.
- Boundary-sensitive population allocation using building/entrance evidence, if needed.
- Counts of records retrieved are not evidence that the source inventories all real parking.

## Access-reviewed update

- Current default excludes controlled and unresolved installation segments.
- [Access method, reconciliation, evidence, and limits](ACCESS.md).
- Full cluster population is retained; remaining curb is not certified unrestricted.
