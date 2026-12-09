# DC population & transit explorer

- **[Play with the live map](https://www.sparktacus.io/dc-transit/)**
- **[Open the full-screen map](https://www.sparktacus.io/dc-transit/map.html)**
- **[Read the calculation notebooks](notebooks/README.md)**
- [Website source](https://github.com/marinertt/marinertt.github.io/tree/main/dc-transit)

## What the map shows

- **Blocks:** whole-block resident counts; buff → teal → royal blue.
- **Street colors, default:** residents per weighted bus/rail departure per hour.
  - Muted blue-purple: fewer residents relative to service.
  - Red: more residents relative to service.
  - Red dashes: positive population, zero modeled service.
  - Gray dashes: unknown / not applicable.
- **Street width, default:** distinct route count; thicker means more routes.
- **Advanced options:** combined score and residents per score point.
- **Controls:** service window, bus/rail, walking distance, route/frequency blend, population source, land use, both ratio filters.
- **CSV export:** visible streets and selected population basis.

## Read before interpreting

- Saved WMATA service windows: **December 9 and 12, 2026**.
- Modeled residents: recorded housing units × ACS household residents per housing unit.
- Alternative numerator: 2020 Census total population.
- Block colors show **counts**, not residents per acre.
- Ratios repeat the **full adjacent block population on each connected face**.
- Repeated face numerators are **not additive**.
- Estimates do not measure actual riders, road traffic, capacity, or unmet demand.
- Missing data remain unknown; zero service has a separate status.

## Repository guide

| Path | Contents |
| --- | --- |
| `notebooks/` | Numbered, executed math walkthroughs and statistical analysis |
| `transit_connectivity/` | Transit scoring, population/land-use models, map builder, tests |
| `dc_parking_transit.py` | GTFS download and service summaries |
| `docs/` | Formula reference and source notes |
| `docs/archive/` | Original research plan, historical methodology, saved pilot results |
| `notebooks/archive/` | Original Southwest parking pilot |

## Use locally

- Existing cached build: double-click `Open Transit Map.command`.
- Fresh clone: use the live map first; large inputs and generated maps are excluded from Git.
- Python **3.13 recommended** for notebooks.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-notebooks.txt
jupyter lab notebooks/
```

- Notebooks 00–05: runnable examples; no API key required.
- Notebook 06: full city analysis; requires cached transit payload and original blockface geometry.
- [Build / refresh commands](transit_connectivity/README.md)
- [Sources and reuse terms](docs/SOURCES.md)

## Checks

```sh
python3 -m unittest discover -s transit_connectivity -p 'test_*.py'
```

- Install Shapely/NumPy for the spatial-model tests.
- Keep `.env`, raw downloads, generated outputs, and local environments out of Git.
- Current statistical result: route/frequency correlation **0.95–0.97**; changing 70/30 → 50/50 shifts scores about **1–1.7 points** on average.
- Statistical significance is conditional on the spatial-test assumptions; it does not establish predictive accuracy.
