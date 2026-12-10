# DC parking research: Public Transport + Parking

- **[Open the research tabs](https://www.sparktacus.io/dc-transit/)**
- [Public Transport](https://www.sparktacus.io/dc-transit/#public-transport): residents relative to nearby bus/rail service.
- [Parking](https://www.sparktacus.io/dc-transit/#parking): mapped curb length, administrative evidence, and verification gaps.
- [Website source](https://github.com/marinertt/marinertt.github.io/tree/main/dc-transit).

## Two areas, matching tabs

| Folder | Purpose | Start here |
| --- | --- | --- |
| `transit/` | Existing transit model, map, and math notebooks | [Transit guide](transit/README.md) |
| `parking/` | Neighborhood parking evidence, source audit, and notebooks | [Parking guide](parking/README.md) |
| `docs/` | Shared formula references, sources, historical research | [Calculations](docs/CALCULATIONS.md) |
| `notebooks/` | Compatibility index and original pilot archive | [Notebook index](notebooks/README.md) |

## What the numbers mean

- **Transit ratio:** whole adjacent block residents ÷ walk-adjusted hourly departures.
- Block population repeats across faces; never sum repeated numerators as unique people served.
- **Parking:** mapped curb length, including records with missing quantities; no conversion into spaces.
- [Current length method](parking/docs/LENGTH.md).
- Meter counts overlap curb data; never add the two sources.
- Facility licenses are leads, not verified distinct public garages or capacity.
- **Current parking availability / occupancy:** not measured.
- **Neighborhoods:** DC planning clusters; not official neighborhood boundaries.

## Verified source audit · December 10, 2026

- 46 planning clusters; 6,012 Census blocks; **689,545 residents (2020)**.
- 300 active parking-license records; 289 mapped; 11 unresolved address locations.
- 20,959 curb records; 1,726 positive counts; **16,984 reported spaces**.
- 19,233 curb counts missing; positive-count reporting **8.2%**.
- Six curb records outside cluster polygons; retained in city totals / ledger.
- 4,472 meter assets; 14,489 reported meter spaces; separate cross-check only.
- [Audit report and unresolved items](parking/docs/VERIFICATION.md).

## Run locally

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-notebooks.txt
jupyter lab
```

- Transit notebooks: `transit/notebooks/`.
- Parking notebooks: `parking/notebooks/`; start with 00.
- Local cached transit map: double-click `Open Transit Map.command`.
- [Parking collection / recomputation](parking/README.md#reproduce).
- [Transit build commands](transit/transit_connectivity/README.md).
- `.env`, raw caches, local environments: excluded from Git.

## Checks

```sh
python3 -m unittest discover -s transit/transit_connectivity -p 'test_*.py'
python3 -m unittest discover -s parking/tests -p 'test_*.py'
```

- Research-folder moves preserve the transit formulas and defaults.
- Public site folders: `dc-transit/transit/` and `dc-transit/parking/`.
- Existing `/dc-transit/map.html` redirects to the transit map.
