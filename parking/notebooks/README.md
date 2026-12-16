# Parking calculation notebooks

- **[Current rule-map mathematics](current/README.md)**: sources, statistics, missing data, colors, section model, geographic ratios, category combinations and scenarios.
- [Rendered current notebooks](../web/methods/index.html).
- Earlier notebooks below are retained as historical calculation/audit stages. Their geometry-only combination totals are superseded by the shared-interval model.

## Historical notebook stages

- **Historical length inventory: [03 · Curb length](03_curb_length.ipynb).**
- 00–02: preserved source/count audit; not the current map measure.

- [00 · Sources and verification](00_sources_and_verification.ipynb): exact snapshot, IDs, hashes, metadata, extraction limits.
- [01 · Neighborhood calculations](01_neighborhood_calculations.ipynb): assignment, totals, reporting, population benchmark, chart.
- [02 · Limits and field audit](02_limits_outliers_and_field_audit.ipynb): outliers, boundaries, Fourth Street SW, pending field sample.
- Run in order; Python 3.13 recommended.
- Input archive restored from the public immutable snapshot if absent; SHA-256 verified.
- `DC_PARKING_ROOT`: optional repository-root override.
- `DC_PARKING_SNAPSHOT`: optional explicit alternative snapshot; compare vintages before publishing.
- [Parking guide](../README.md).
- [Sibling Public Transport notebooks](../../transit/notebooks/README.md).

- [04 · Access review](04_access_review.ipynb): restricted sites, boundary uncertainty, reconciled lengths, Fourth Street regression.

- [05 · Expanded access review](05_expanded_access_review.ipynb): exact restricted-road records, evidence limits, adjacent-street retention.

- Parking what-if: select curb sections, compare both ratios, undo/reset. [06 · What-if math](06_parking_what_if.ipynb).

- [07 · Highway correction](07_highway_exclusions.ipynb): then-current highway-free supply, revised ratios, preserved Fourth Street sides, rebuilt scenario checks.

- [08 · Wharf curb eligibility](08_wharf_curb_eligibility.ipynb): then-current Wharf/Maine exclusions, opposite-side preservation, and revised scenarios.

- [09 · Current Southwest frontages](09_southwest_frontages.ipynb): all Maine Avenue sides, Arena Stage frontage, temporary curb, and revised scenarios.

- [10 · Bridge and South Capitol exclusions](10_bridge_exclusions.ipynb): stage totals, partial road clips, grade uncertainty, and what-if geometry verification.

- [11 — Sign classifications and curb joins](11_sign_classification.ipynb): CDS-aligned categories, frozen counts, unresolved native references.

- [12 — Combined curb-rule lengths](12_combined_curb_rule_lengths.ipynb): same-side overlap removal, requested category union, and prohibited/reserved overlap.

- [13 — Neighborhood lengths per resident](13_neighborhood_rule_lengths.ipynb): boundary clipping, Census denominators, and reconciliation.

- [14 — Ward and ANC rule lengths](14_ward_anc_rule_lengths.ipynb): independent geographic allocation, Census-block populations, and per-1,000 rates.

- [15 — SMD rule lengths](15_smd_rule_lengths.ipynb): published SMD populations, parent-ANC selection, and rate reconciliation.
