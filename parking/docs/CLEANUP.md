# Repository cleanup · December 16, 2026

- Replaced conflicting current-release claims with one current model guide.
- Added repository layout, development commands, and shared verification targets.
- Moved three superseded map builds out of the publishable web directory; preserved exact bytes and hashes.
- Moved original extracted sign uploads under ignored source data; recorded original paths, new paths, sizes, and hashes.
- Preserved current explorer, API release bytes, source caches, dated reports, historical notebooks, and legacy geography dependencies.
- Root notebook requirements now include the parking requirements, including the official SMD workbook reader.
- Reformatted Python source and tests consistently; added pinned formatter and repeatable style commands.
- Removed stale current-model language from the historical notebook index.
- Export and publication remain separate actions.

## Verification

- 26 transit and 72 parking Python tests passed.
- JavaScript scenario, all 64 category combinations, full 128,086-section payload checks passed.
- Prepared API: 11 file hashes, 121,256 signs, 118,540 sign–zone links, original CSV fields verified.
- Fresh site export passed map interactions, scenario editing, all geography views, overlap inspection, and mobile checks.
- Download-page browser checks verified every data URL and byte size.
- Entry-point documentation links and moved-file hashes verified.
- All 58 Python source/test files pass the pinned formatter check.
- No data recollection, model changes, remote push, or publication performed.

## Earlier cleanup history

# What changed and why

## Sources and numbers

- Re-downloaded six DC layers; saved exact selected attributes, geometry, metadata, timestamps, hashes.
- Recomputed imported headline totals from the fresh source records.
- Retained unresolved / outside / boundary records in a complete assignment ledger.
- Validated quantity states; kept missing values unknown.
- Reconciled Census population independently; kept 2020 denominator explicit.
- Added boundary sensitivity; retained reported outliers for review.
- Kept meter data separate from curb counts.
- Removed any implication of measured vacancies or verified public capacity.

## Code and notebooks

- Replaced notebook-only business logic with `src/collect.py` and `src/analyze.py`.
- Replaced GDAL dependency with Shapely + pyproj.
- Three current, executed notebooks: source verification; neighborhood math; limitations/field audit.
- Preserved all original imports in `archive/imported/`, including both specification versions.
- Removed the imported preview from the production path; new view builds from the audited snapshot.
- Replaced hardcoded purple six-face inference with a separate, clearly labeled RPP-centerline overlay.
- Seeded field sample retained as pending work; zero visits reported.

## Structure and site

- Research siblings: `transit/` and `parking/`.
- Website siblings: `dc-transit/transit/` and `dc-transit/parking/`.
- Two addressable tabs: Public Transport (default), Parking (`#parking`).
- Preserved `/dc-transit/map.html` and old aggregate downloads for compatibility.
- Short current READMEs; detailed historical specs remain archived.
- Source ZIP and matching KPI/map files grouped under one immutable snapshot ID.

## Curb-length map redesign

- Transit-style sidebar, full-height map, advanced options, and legend.
- Replaced quantity-based display with mapped curb length; no space conversion.
- Added independent side lengths, boundary clipping, overlap removal, and a length ledger.
- Fourth Street SW missing-count records now contribute measured length on both sides.
- Current derivation: `src/lengths.py`; notebook 03; versioned `20261210-curb-length` release.
