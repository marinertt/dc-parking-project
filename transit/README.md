# Public Transport

- **[Public Transport tab](https://www.sparktacus.io/dc-transit/#public-transport)**
- [Map / pipeline guide](transit_connectivity/README.md).
- [Executed calculation notebooks](notebooks/README.md).
- [Sibling Parking research](../parking/README.md).

## Contents

- `transit_connectivity/`: walking access, transit scoring, population, land use, map, tests.
- `notebooks/`: numbered mathematical walkthroughs and frequency/route analysis.
- `dc_parking_transit.py`: GTFS download / schedule summaries.
- `transit_data/`, `transit_results/`: local feed caches and generated summaries; ignored.

## Interpretation

- Main ratio: residents per hourly departure, adjusted for walking distance.
- Width: distinct route count by default.
- Composite measures: advanced choices.
- Not actual riders, road traffic, capacity, or a step-free access guarantee.
- Population: modeled household residents or historical 2020 Census total.
- Default windows: December 9 and 12, 2026; not live arrivals.
