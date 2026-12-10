# Calculation notebooks

- Read in numbered order.
- Python 3.13 recommended.
- Install `requirements-notebooks.txt` from the repository root.
- Notebooks 00–05: executable worked examples; no API key or raw downloads.
- Notebook 00: optional local cached-city summary.
- Notebook 06: full cached-city statistical analysis; requires payload + original blockfaces.
- Formula demonstrations are synthetic; city results are labeled separately.

| Notebook | Coverage |
| --- | --- |
| [00 · Model overview, inputs, and units](00_model_overview.ipynb) | Worked formulas, assumptions, examples |
| [01 · Walking access, schedules, and transit scores](01_walking_and_transit_score.ipynb) | Worked formulas, assumptions, examples |
| [02 · Housing units, residents, and block associations](02_housing_and_population.ipynb) | Worked formulas, assumptions, examples |
| [03 · Parcel frontage and land-use classification](03_frontage_land_use.ipynb) | Worked formulas, assumptions, examples |
| [04 · Whole-block ratios, zero service, and filters](04_resident_service_ratios.ipynb) | Worked formulas, assumptions, examples |
| [05 · Color bands, street widths, and exports](05_map_colors_widths_and_exports.ipynb) | Worked formulas, assumptions, examples |
| [06 · Frequency vs routes](06_frequency_routes_statistical_analysis.ipynb) | Effect sizes, spatial tests, sensitivity, limitations |
| [Archived parking pilot](../../notebooks/archive/dc_parking_pilot.ipynb) | Original Southwest source exploration; live network queries |

- [Live map](https://www.sparktacus.io/dc-transit/)
- [Concise formula reference](../../docs/CALCULATIONS.md)
- [Pipeline commands](../transit_connectivity/README.md)
