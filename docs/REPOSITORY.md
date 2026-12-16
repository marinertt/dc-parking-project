# Repository layout

- `transit/`: Public Transport research, application, tests, and notebooks.
- `parking/`: Parking research, application, tests, and notebooks.
- `docs/`: shared development guide, formulas, and source references.
- `notebooks/`: compatibility index and original pilot archive.
- `Makefile`: common local verification commands.

## Source versus artifacts

- `parking/data/`: local frozen inputs; ignored, never a general cleanup target.
- `parking/reports/`: dated audit evidence; retain hashes and historical comparisons.
- `parking/web/api/v1/`: reviewed immutable downloads; preserve published release bytes.
- `parking/web/methods/`: rendered and downloadable copies of executed current notebooks.
- `parking/archive/map-builds/`: superseded payloads, with byte lengths and SHA-256 inventory.
- Latest schema-4 files in `parking/web/` remain pinned inputs to the schema-5 builder; they are not the active UI.
- Transit inputs/outputs and local Python environments are ignored caches; existing environments remain untouched.

## Preservation

- Original extracted sign files moved from the root to `parking/data/imports/original-sign-export/`.
- Move ledger: `parking/reports/20261216-repository-cleanup.json`.
- Notebook and report paths remain stable to preserve relative links and reproducibility.
- No raw inputs, immutable API releases, or historical notebooks were deleted.
