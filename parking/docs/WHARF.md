> Historical first correction. [Current scope: both Maine Avenue sides and Arena Stage frontage](SOUTHWEST_FRONTAGES.md).

# Wharf curb eligibility correction · December 14, 2026

- Current release: `20261214-no-wharf-curbs`.
- Evidence: user local observation that curb parking is unavailable inside The Wharf, followed by explicit confirmation to exclude the Wharf-facing side of Maine Avenue.
- [Wharf parking information](https://www.wharfdc.com/getting-here/car-parking/) lists underground garages and entrance streets. It supports identifying garage approaches; it does **not** establish the legal parking status of every curb. No claim of a complete signage survey.

## Exact scope

- 39 source records excluded; 5,676.666 m removed from cluster supply.
- Internal Wharf Street: source blocks 600–900.
- Legacy Water Street SW: source blocks 500–800 only. Other Water Street locations remain separate.
- District Square, Parker Row, Pearl Street, Riley Street, Sutton Square: source block 0.
- M Place SW: source block 600.
- Wharf-facing Maine Avenue sides: 600 S/W, 700 S/W, 800 W, 900 S, 1100 S.
- West-side labels on curved Maine Avenue blocks face the Wharf; the corresponding east/north sides are retained.
- Maine Avenue 1200 and later blocks are outside this rule. Whole selected source records are excluded; the long 1100 S record includes the approach beyond the main development frontage.
- Both Fourth Street sides remain; unrelated Water Street blocks near Buzzard Point remain.
- Garage facilities remain a separate reference layer. Garage approaches are not converted into curb supply or garage capacity.

## Reconciliation

| Default scope | Before | Corrected |
| --- | ---: | ---: |
| All clusters · candidate curb | 3,545.813 km | 3,540.136 km |
| Southwest / Cluster 9 · candidate curb | 76.622 km | 70.946 km |
| Southwest · m per 1,000 residents | 4,685.227 | 4,338.115 |

- Population remains 16,354 in Cluster 9. Inverse ratio: 100 × population / candidate curb metres.
- Source union excluded: 5,676.682 m; assigned-cluster change: 5,676.666 m. Small precision-grid differences are disclosed in verification.
- All highway exclusions and controlled-site exclusions remain in force.
- Wharf curb is absent from normal and audit map data, ratios, and what-if sections.
- What-if sections rebuilt: 197,292 disjoint sections, no more than 25 m each.
- Exact raw-geometry check found no remaining eligible source overlaps longer than 2 cm with the excluded Wharf lines.
- `wharf_exclusions.csv`: IDs, source labels, reasons, and original projected lengths. `cluster_access.csv`: prior highway-free baseline, Wharf removal, revised totals/ratios.
- Earlier snapshots and notebooks are retained as historical releases. Remaining citywide curb is still a candidate inventory; parking-rule verification is incomplete.

## Rebuild

```sh
python3 parking/src/access.py parking/data/20261213-no-highways parking/data/20261214-no-wharf-curbs parking/data/20261213-no-highways/restricted-sites.geojson parking/data/20261213-no-highways/access-registry.json parking/data/20261213-no-highways/restricted-sites-metadata.json parking/data/20261213-no-highways/restricted-sites-source.json --exclude-highways --exclude-wharf
python3 parking/src/scenario_sections.py parking/data/20261214-no-wharf-curbs parking/data/20261214-no-wharf-curbs/results/scenario-sections-v1.json.gz
python3 parking/src/export_site.py parking/data/20261214-no-wharf-curbs --site-root /path/to/marinertt.github.io
```

- Parent must be the highway-free, pre-Wharf snapshot; the builder rejects applying the same correction twice.
- Notebook 08 verifies exclusions, opposite-side preservation, revised ratios, and what-if reconciliation.
