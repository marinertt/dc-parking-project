# DC transit and parking research

- [Public research tabs](https://www.sparktacus.io/dc-transit/): Public Transport and Parking.
- [Prepared parking data](https://www.sparktacus.io/parking/raw-labeled-curb-data/): labeled signs, curb zones, street sides, and download metadata.

| Research area | Code and map | Calculations |
| --- | --- | --- |
| Public Transport | [transit/](transit/README.md) | [Transit notebooks](transit/notebooks/README.md) |
| Parking | [parking/](parking/README.md) | [Current parking notebooks](parking/notebooks/current/README.md) |

## Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-notebooks.txt
```

- Python 3.13 recommended; Node.js required for JavaScript checks.
- `make check`: Python tests, scenario math, category combinations, and full parking payload integrity.
- `make notebooks`: open Jupyter Lab.
- [Development and export commands](docs/DEVELOPMENT.md).
- [Repository layout](docs/REPOSITORY.md).

## Interpretation

- Transit: adjacent block residents per walk-adjusted hourly departure; repeated block populations are not unique riders served.
- Parking: modeled curb metres per 1,000 residents; lower ratios indicate less relative curb supply.
- Parking default combines permitted, scheduled, sweeping/event, and unknown evidence; overlapping categories count once.
- Unknown rules do not establish permission; timed restrictions differ from all-week prohibitions.
- Population: 2020 Census; neighborhood views use planning clusters.
- Neither map measures live occupancy, vacancies, actual ridership, or surveyed parking capacity.

## Reproducibility

- Current methods: [parking explorer](parking/docs/RULE_EXPLORER.md), [transit calculations](docs/CALCULATIONS.md).
- Frozen audits: `parking/reports/`; immutable public data: `parking/web/api/v1/`.
- Downloaded inputs, credentials, environments, and caches stay outside Git.
- Prior notebooks and releases remain available as historical research; start with each area's current guide.
