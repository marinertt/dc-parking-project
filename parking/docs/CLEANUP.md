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
