# Development

## Checks

```sh
make check           # Both Python suites and parking JavaScript checks
make check-data      # Full prepared-data checksums, original fields, joins
make notebooks       # Jupyter Lab
```

- No network collection or publishing during `make check`.
- Node.js is required; browser checks additionally require Playwright and Chrome.
- Browser test against an exported local site:

```sh
NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 node parking/tests/rule-explorer.browser.cjs
NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 node parking/tests/prepared-data-api.browser.cjs
```

## Code style

- Install `requirements-dev.txt` for the pinned Black formatter.
- `make format`: format Python source and tests.
- `make format-check`: verify formatting without changing files.
- Formatting does not regenerate immutable data releases.

## Parking model and methods

```sh
python3 parking/src/build_rule_explorer.py . parking/web
python3 parking/src/audit_rule_explorer_sources.py . parking/reports/20261216-rule-explorer
# Execute parking/notebooks/current/ before rendering changed results.
python3 parking/src/render_method_notebooks.py parking/notebooks/current parking/web/methods parking/web/curb-rule-explorer-audit.json
```

- Collect fresh inputs into new snapshot directories; never overwrite reviewed releases.
- [Collectors, classification, assumptions](../parking/docs/RULE_EXPLORER.md).
- [Prepared API generation and verification](../parking/docs/PREPARED_DATA_API.md).
- [Transit pipeline](../transit/transit_connectivity/README.md).

## Export to a website checkout

```sh
python3 parking/src/export_site.py parking/data/20261214-bridge-exclusions --site-root /path/to/marinertt.github.io
```

- Copies active app assets, supporting legacy inventory snapshot, methods, and prepared downloads.
- Also builds the stable `/parking/raw-labeled-curb-data/` shortcut when the API manifest is present.
- Site export is a local file operation; review and test the website diff before publishing.
- Historical builds in `parking/archive/` are excluded from app export.
- Keep public download release files byte-identical; use a new release for changed data.
