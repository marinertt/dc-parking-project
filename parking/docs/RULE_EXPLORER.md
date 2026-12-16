# Current curb-rule explorer

## Panel

- Geographic / political unit: neighborhood (planning cluster), ward, ANC, or SMD; parent-ANC filter for SMDs.
- Curb categories: dropdown checkboxes. Select any combination; the included categories are listed below it.
- Selected mapped length: union of the chosen categories on shared native intervals, not the sum of category totals.
- What-if: enable click editing, remove/restore sections up to 25 m, undo, or reset. Edits remain local until reset/reload.
- Advanced: exclude all-week/reserved overlaps; inspect overlaps; original/what-if area shading; display controls.
- Definitions: category meanings, overlap totals, nonadditive category breakdown, boundary allocation, sources, limitations.

## Current math

- [Executed notebooks](../notebooks/current/README.md).
- Native block-face + route + street side defines a separate curb face. Opposite sides remain separate.
- Split at every native route-measure endpoint. The active source rules determine each interval's category mask.
- Use the shortest covering source zone for proportional geometry placement. This assumes uniform route calibration along the source geometry; it is modeled reference length, not surveyed curb capacity.
- Apply the previous reviewed access/highway/Wharf/Maine/Arena/South-Capitol/bridge masks. Excluded reference curbs have a conservative 8 m alignment buffer; bridge footprints have 1 m.
- Split surviving geometry into sections at most 25 m long. Each section stores all covering native zone IDs and its apportioned length in each geography.
- Include a section once if any selected category covers it. Optional all-week/reserved exclusion removes it from all selected totals.
- Removed IDs form a set. Subtract each section's allocated length once; keep population fixed. Recolor every affected area using the same fixed scale.
- Metres per 1,000 residents = selected mapped metres × 1,000 / 2020 residents. No population means an unavailable ratio.
- Geographic views are alternatives, not additive. Shared boundary pieces count once within a view; unassigned length remains audited.
- Source populations: neighborhoods retain the original planning-cluster totals; ward/ANC use block allocation; SMD use published Office of Planning Census totals.

## Model revision

- Previous default geometry-only union: **2,148.8 km**.
- Current default shared-interval union: **1,646.8 km**.
- Current default excluding all-week/reserved overlaps: **997.0 km**.
- Shifted line copies can represent the same native curb interval. The prior geometry-only approach could count those copies separately and miss overlaps.
- Preserve this comparison and the proportional-placement limitation. These are changes in the model, not a claim that physical parking disappeared.
- 39 zero-length / unresolved-measure records contribute no inferred length. Missing segmented/NoZone coverage is never interpreted as parking permission.

## Map overlap inspection

- Magenta: more than one selected category shares the section; its length counts once.
- Advanced overlap highlights distinguish multiple selected categories from selected evidence also carrying all-week/reserved rules.
- Click a section in inspect mode for all covering rule schedules, exceptions/review flags, source zone IDs, and apportioned geography lengths.
- Editing mode changes the same shared physical section across categories and geography views. Removed sections are dashed charcoal and remain clickable to restore.

## Rebuild and verify

```sh
python3 parking/src/build_rule_explorer.py . parking/web
python3 parking/src/audit_rule_explorer_sources.py . parking/reports/20261216-rule-explorer
# Execute the current notebooks before rendering updated results.
python3 parking/src/render_method_notebooks.py parking/notebooks/current parking/web/methods parking/web/curb-rule-explorer-audit.json
python3 -m unittest discover -s parking/tests
node parking/tests/rule-explorer-math.test.cjs
node parking/tests/rule-explorer-model.test.cjs
NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 node parking/tests/rule-explorer.browser.cjs
```

- The builder verifies the pinned classified-zone and geography payload hashes. Required input caches are documented in the source notebooks.
- Execute current notebooks before rendering changed results; the renderer rejects unexecuted/error cells.
- Versioned payload filenames and an uncached schema-5 manifest prevent stale data/control combinations.
- `reports/20261216-rule-explorer/` contains the current model audit and input/API provenance.
- `build_rule_explorer.py` writes a new immutable payload/manifest. Archive matching reports and rerun notebooks after changing inputs.
- Existing legacy curb-inventory map and its historical what-if baseline remain separate.

- Unsupported source records can carry nonzero raw route spans even when their geometry length is zero. These are coverage gaps, not zero physical curb extents or evidence of parking permission; notebook 00 lists them.
