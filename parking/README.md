# Parking

- [Parking tab](https://www.sparktacus.io/dc-transit/#parking).
- [Raw labeled data](https://www.sparktacus.io/parking/raw-labeled-curb-data/).
- [Current methods](docs/RULE_EXPLORER.md) · [Executed notebooks](notebooks/current/README.md) · [Data schema and API](docs/PREPARED_DATA_API.md).

## Current model

- **Rule explorer, schema 5:** shared native curb intervals, retained category overlaps, selectable what-if removals.
- Views: planning cluster, ward, ANC, or single-member district (SMD).
- Default selection: permitted with conditions, scheduled restrictions, sweeping/event restrictions, unknown.
- Count each selected interval once; optional exclusion removes all-week/reserved overlaps.
- Default selected length: **1,646.8 km**; excluding blocked overlaps: **997.0 km**.
- Ratio: selected mapped metres × 1,000 ÷ 2020 residents.
- Fixed population during what-if edits; removed sections update every affected geography.
- Lower ratios show greater relative pressure; colors and thresholds are specified in the payload and current notebook 01.
- Modeled reference geometry; no conversion to spaces, live vacancies, or legal-permission guarantee.

## Structure

| Folder | Role |
| --- | --- |
| `src/` | Collectors, classification, interval model, audits, exports |
| `web/` | Publishable app, current payload, methods, immutable data API |
| `notebooks/current/` | Five executed notebooks for the active model |
| `notebooks/00–15` | Historical model stages; retain original paths |
| `reports/` | Dated evidence, hashes, quality checks, reconciliation |
| `data/` | Ignored local source downloads and working artifacts |
| `archive/` | Original imports and superseded map builds |
| `tests/` | Python, JavaScript math/model, and browser checks |
| `templates/` | Stable public-download page template |

## Build and check

```sh
python3 parking/src/build_rule_explorer.py . parking/web
python3 parking/src/audit_rule_explorer_sources.py . parking/reports/20261216-rule-explorer
make check
```

- Install root `requirements-notebooks.txt`; it includes parking dependencies.
- Required frozen caches and API provenance: current notebook 00 and `reports/20261216-rule-explorer/input-provenance.json`.
- Execute current notebooks after changing calculations; then render with the command in [Development](../docs/DEVELOPMENT.md).
- Verify public prepared data with `make check-data`.
- Export instructions: [Development](../docs/DEVELOPMENT.md); export does not publish or push.

## Historical evidence

- [Source audit](docs/VERIFICATION.md): original inventory counts and missingness.
- [Length inventory](docs/LENGTH.md): older source-curb model.
- [Access exclusions](docs/ACCESS.md), [Wharf](docs/WHARF.md), [frontages](docs/SOUTHWEST_FRONTAGES.md), [bridges](docs/BRIDGES.md): exclusion evidence retained by the current model.
- [Sign classification](docs/SIGN_CLASSIFICATION.md): source categories, joins, and staged model history.
- [Cleanup record](docs/CLEANUP.md).
- Historical geometry-only combined totals are superseded; use the current interval-model notebooks.
