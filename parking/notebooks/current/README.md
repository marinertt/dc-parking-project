# Current parking rule calculations

- Start here for the current category-combination and what-if map.
- [Read rendered notebooks](../../web/methods/index.html).
- Historical notebooks 00–15 describe prior stages; their geometry-only combination totals are superseded.

| Notebook | Coverage |
| --- | --- |
| [00 — Sources and quality](00_sources_quality_and_missingness.ipynb) | APIs, retrieval filters, counts, hashes, missing data |
| [01 — Rules and colors](01_rules_schedules_and_colors.ipynb) | Source classifications, schedules, uncertainty, street/area colors |
| [02 — Shared sections](02_shared_sections_overlaps_and_adjustments.ipynb) | Native intervals, overlap removal, masks, model revision |
| [03 — Geographies and residents](03_geographies_residents_and_rates.ipynb) | Boundaries, Census denominators, rates, shared-edge allocation |
| [04 — Combinations and what-if](04_category_combinations_and_what_if.ipynb) | Dynamic category unions, removals, undo/reset, fixed-population comparison |

- Install `parking/requirements.txt`; run from the project checkout.
- Each notebook verifies the pinned payload hash before calculations.
- Frozen inputs/provenance: `parking/reports/20261216-rule-explorer/`.
- The versioned explorer payload is in `parking/web/`.
