- [Prepared sign/curb downloads and static data API](docs/PREPARED_DATA_API.md).
- **Current rule explorer:** [methods and panel](docs/RULE_EXPLORER.md) · [executed notebooks](notebooks/current/README.md).

- **Current release: `20261214-bridge-exclusions`.** [Bridge and South Capitol correction](docs/BRIDGES.md) · [Verification notebook](notebooks/10_bridge_exclusions.ipynb).

# Parking curb length by planning cluster

- [Four curb parking categories](web/curb-parking-categories.html): prohibited, permitted with conditions, reserved/special use, unknown.

- [Parking-sign classification, colors, and curb joins](docs/SIGN_CLASSIFICATION.md) · [Searchable color catalog](web/sign-classifications.html).

- **[Parking tab](https://www.sparktacus.io/dc-transit/#parking)**
- [Executed notebooks](notebooks/README.md).
- [Verification report](docs/VERIFICATION.md).
- [Calculations and display rules](docs/METHODS.md).
- [Sources / frozen downloads](docs/SOURCES.md).

## This release

- **Current map: curb length only**, not space counts.
- [Length method and layout](docs/LENGTH.md).
- [Current executed length notebook](notebooks/03_curb_length.ipynb).
- Same sidebar / full-height-map layout as Public Transport.

- Dated administrative supply evidence; **not available spaces now**.
- Missing-count curb records retained; access-reviewed site segments excluded by default.
- Mapped curb length and metres per 1,000 residents; both sides included.
- License leads and permit centerlines have separate symbols.
- No inferred public garage capacities, occupancy, or vacancies.

## Folder guide

| Folder | Contents |
| --- | --- |
| `src/` | Source collector, audited aggregation, snapshot resolver |
| `notebooks/` | Current source verification, math, limitations / field audit |
| `docs/` | Current methods, sources, verification, cleanup record |
| `reports/20261210-source-audit/` | Auditable indicators, assignments, outliers, sensitivity, pending sample |
| `data/` | Immutable local raw inputs and generated artifacts; ignored |
| `archive/imported/` | Original notebooks, both spec versions, original preview; historical inputs |
| `web/` | Parking-tab HTML, controls, map, source downloads |
| `tests/` | Missing/zero/invalid quantity and undefined-rate checks |

## Reproduce

```sh
pip install -r parking/requirements.txt
jupyter lab parking/notebooks/
```

- Notebook 00: restore the exact public source ZIP if local data are absent; verify its SHA-256.
- Notebook 01: recompute neighborhood assignment and indicators from source files.
- Notebook 02: review outliers, boundaries, Fourth Street SW evidence, pending field sample.
- Fresh source extraction (new output directory required):

```sh
python3 parking/src/collect.py --output parking/data/NEW_SNAPSHOT_ID
python3 parking/src/analyze.py parking/data/NEW_SNAPSHOT_ID
```

- Python 3.13 recommended; Shapely + pyproj replace the imported notebooks' GDAL dependency.
- No API key for these DC feeds.
- Refresh in a new directory; review differences before changing the website index.
- Failed extraction: no success manifest; keep the prior published snapshot.

## Read the numbers carefully

- Parking field blank → quantity unknown; not zero parking.
- Positive count → publisher report; not field-verified eligible capacity.
- Reporting percentage → share of records with positive values; not share of physical supply surveyed.
- Meter assets → overlapping administrative cross-check; not additive.
- Whole 2020 Census blocks → one cluster each; no current-population or demand claim.
- Unassigned records → retained separately and in city totals.
- Raw permit text, reservation listings, and lane counts → leads; no automatic capacity conversion.

## Publish a reviewed snapshot

```sh
python3 parking/src/lengths.py parking/data/20261210-source-audit parking/data/20261210-curb-length
python3 parking/src/export_site.py parking/data/20261214-bridge-exclusions --site-root /path/to/marinertt.github.io
```

- Exports app code, exact source ZIP, aggregate payload, CSVs, manifest, and index.
- Archive metadata fixed for reproducibility; identical inputs produce identical SHA-256.
- Run site checks / browser checks before committing the site.
- Update the pinned notebook archive hash when introducing a new snapshot.

- Notebooks 00–02 retain the original source/count audit. Notebook 03 documents the current length map.
- Current app export requires the length release; the earlier count-audit payload is not used by the redesigned map.

- Default map measure: curb metres per 1,000 residents. Red = lower ratio / greater relative pressure; muted colors = higher ratio.

## Access-reviewed update

- Current default excludes controlled and unresolved installation segments.
- [Access method, reconciliation, evidence, and limits](docs/ACCESS.md).
- Full cluster population is retained; remaining curb is not certified unrestricted.

- Expanded access review: nine installations plus White House streets, Blue Plains process roads, and unresolved Capitol Plaza records; see Notebook 05.

- Parking what-if: select curb sections, compare both ratios, undo/reset. [Method and use](docs/SCENARIOS.md).

## Highway correction · December 13, 2026

- Current release: `20261213-no-highways`; supersedes the highway-inflated totals in the December 10 releases.
- Named interstate, freeway, expressway, highway edges are excluded from the numerator, displayed curb records, audit-view supply, and selectable what-if sections.
- Raw source records remain in the source archive; `highway_exclusions.csv` records removed IDs and measured source lengths. Source record lengths can overlap; supply changes use unions.
- Recompute area lengths and both ratios with unchanged population; rebuild what-if geometry from eligible curb.
- Street-name rule: whole-word `INTERSTATE`, `FWY`, `FREEWAY`, `EXPRESSWAY`, `HWY`, `HIGHWAY`. This covers I-295, I-395, I-66, I-695, source-labeled I-95, Anacostia Freeway, and Whitehurst Freeway.
- Parkway names are not blanket-excluded: some are ordinary residential streets. Unnamed/mislabeled ramps and other non-parkable roads still need separate verification.
- Earlier notebooks/releases remain historical; Notebook 07 verifies this correction.
