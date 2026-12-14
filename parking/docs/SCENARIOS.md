# Parking what-if scenarios

- Current baseline: `20261214-bridge-exclusions`; [current eligibility rules](BRIDGES.md).
- Enable **Select curb sections on the map**, zoom to 16+, click sections to remove or restore.
- Sections are at most 25 m; opposite street sides are independent where eligible.
- Undo reverses the latest action. Reset restores the baseline. Turning selection off keeps edits active; reloading clears them.
- Current area/evidence filters determine displayed effects; selections elsewhere remain saved in the page.
- Area shading, map banner/tooltips, metrics, and neighborhood comparison use remaining length.
- Original → what-if values show both ratios in the sidebar.

## Math

- L = eligible baseline curb metres; D = selected disjoint section metres; P = fixed 2020 residents.
- Remaining = max(0, L − D).
- Metres / 1,000 residents = 1,000 × remaining / P. Lower means less curb per resident.
- Residents / 100 m curb = 100 × P / remaining. Higher means more residents relative to curb.
- No population: no population-normalized curb ratio. No remaining curb: display **No remaining curb** for the inverse.
- Example: 1,000 m, 500 residents, remove 200 m → 800 m. Ratios: 2,000 → 1,600 m / 1,000 residents; 50 → 62.5 residents / 100 m.
- City ratios use summed metres and fixed city residents; neighborhood ratios are not averaged.

## Geometry and limits

- Projected measurement in EPSG:26985, precision grid 0.001 m; cluster clipping and access/road exclusions precede selection.
- Coincident geometry unioned; evidence precedence: policy review, paid policy, permit zone, inventory only.
- 194,685 disjoint selectable sections, no more than 25 m each; approximately 5.7 MB compressed, SHA-256 checked on first use.
- Rounded display coordinates do not determine subtraction; stored projected lengths do.
- Reconciliation to baseline KPIs is recorded in section metadata; tiny precision-grid residuals are disclosed.
- Highway, Wharf, Maine Avenue, Arena Stage frontage, South Capitol corridor, and bridge-mask exclusions remain uneditable and excluded in audit mode. Controlled-site audit supply remains a separate advanced comparison.
- No parking-space conversion, occupancy, relocation, population change, or arbitrary cut point within a section is modeled.
- Supplemental scenario files are versioned alongside the frozen snapshot. Original raw records and prior releases remain available for audit.
- Current verification: Notebook 10; earlier notebooks are pinned to historical releases.
