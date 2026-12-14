# Parking what-if scenarios

## Use the map

- Choose an area; open **What if parking is removed?**
- Enable **Select curb sections on the map**, then zoom to street level (16+).
- Click a teal curb section to remove it; click its dashed charcoal line to restore it.
- Sections are at most 25 metres; opposite sides are independent.
- Undo reverses the latest selection. Reset restores all curb.
- Turning selection off keeps the scenario active; Reset or reload clears it.
- Source data are unchanged. Edits are local to the current page and stay while switching research tabs.
- Area shading, main metrics, comparison table, and map tooltips use remaining scenario length.
- Sidebar and map banner show original → what-if ratios for the current area/filter.
- Selections outside the current area/filter remain selected and resume contributing when that scope is shown again.
- Restricted and unresolved-site curb cannot be selected. Advanced audit scope may include it in the baseline, but it remains uneditable.

## Math

- L = original curb metres in the selected area/evidence scope.
- D = sum of selected disjoint section lengths within that scope.
- P = full 2020 cluster residents, unchanged by the scenario.
- Remaining length = max(0, L − D).
- Curb ratio = 1,000 × remaining length / P, in **metres / 1,000 residents**. Lower means less curb per resident.
- Inverse ratio = 100 × P / remaining length, in **residents / 100 metres of curb**. Higher means more residents relative to curb.
- Zero population: no resident-normalized curb ratio. Zero remaining curb with residents: display **No remaining curb** for the inverse.
- Example: 1,000 m and 500 residents → remove 200 m → 800 m remains. Curb ratio 2,000 → 1,600 m / 1,000 residents; inverse 50 → 62.5 residents / 100 m.
- Whole-city results sum removed metres and use the fixed city population; no averaging neighborhood ratios.

## Geometry and verification

- Pinned source: `20261213-no-highways`, retaining its access exclusions.
- Reuse the projected cluster clipping and access model; select candidate geometry only.
- Union coincident geometry, then partition evidence in the existing precedence: policy review, paid policy, permit zone, inventory only.
- Split resulting line components into equal pieces no longer than 25 m, measured in EPSG:26985.
- Display coordinates are rounded to 7 decimal places; subtraction uses projected measured lengths, not screen distance or rounded coordinates.
- Stable section IDs in a versioned file; a Set prevents selecting a section twice.
- 197,292 sections; approximately 5.7 MB compressed, fetched and SHA-256 checked on first use.
- Reconciliation to existing candidate KPIs: maximum absolute per-cluster residual 0.303 m, caused by precision-grid evidence overlays. No recalibration of published baseline totals; remaining length is clamped at zero.
- Supplemental files: `scenario-sections-v1.json` (metadata, input hashes) and `.json.gz` (section lengths/geometry and reconciliation), alongside the frozen snapshot. Original payload and source archive hashes remain unchanged.
- Notebook 06 verifies section totals and both ratio directions; browser tests exercise selection, undo, reset, area changes, and mobile layout.

```sh
python3 parking/src/scenario_sections.py parking/data/20261213-no-highways parking/data/20261213-no-highways/results/scenario-sections-v1.json.gz
node --test parking/tests/scenario.test.cjs
python3 parking/src/export_site.py parking/data/20261213-no-highways --site-root /path/to/marinertt.github.io
```

## Interpretation limits

- A supply sensitivity exercise; not a parking occupancy, vacancy, or driver relocation forecast.
- No conversion from metres to spaces.
- No redistribution to adjacent neighborhoods, change in population, or transit change is assumed.
- Current source restrictions, driveways, loading zones, and other uncertainty remain.
- Selectable pieces follow source topology; this version does not support arbitrary drawn cut points within a piece.

## Highway correction · December 13, 2026

- Current release: `20261213-no-highways`; supersedes the highway-inflated totals in the December 10 releases.
- Named interstate, freeway, expressway, highway edges are excluded from the numerator, displayed curb records, audit-view supply, and selectable what-if sections.
- Raw source records remain in the source archive; `highway_exclusions.csv` records removed IDs and measured source lengths. Source record lengths can overlap; supply changes use unions.
- Recompute area lengths and both ratios with unchanged population; rebuild what-if geometry from eligible curb.
- Street-name rule: whole-word `INTERSTATE`, `FWY`, `FREEWAY`, `EXPRESSWAY`, `HWY`, `HIGHWAY`. This covers I-295, I-395, I-66, I-695, source-labeled I-95, Anacostia Freeway, and Whitehurst Freeway.
- Parkway names are not blanket-excluded: some are ordinary residential streets. Unnamed/mislabeled ramps and other non-parkable roads still need separate verification.
- Earlier notebooks/releases remain historical; Notebook 07 verifies this correction.

## Wharf correction · December 14, 2026

- Current source: `20261214-no-wharf-curbs`.
- Wharf interior curb and the Wharf-facing side of Maine Avenue are excluded from baselines and selection.
- [Scope, evidence, source IDs, and reconciliation](WHARF.md).
