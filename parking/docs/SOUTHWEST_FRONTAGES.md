> Component rules remain active. [Current totals and bridge policy](BRIDGES.md) supersede the pre-bridge totals below.

# Current Southwest frontage exclusions

- Release: `20261214-sw-frontages`; policy `wharf-curb-v2`.
- Supersedes the earlier Wharf-facing-only correction, which kept the opposite Maine Avenue side.
- User correction: temporary curb is not baseline parking; no parking directly in front of Arena Stage or along Maine Avenue north of The Wharf.

## Included exclusions

- All 20 source records named **Maine Avenue SW**, both sides, including the northwest continuation in source blocks 1200–1500.
- Arena Stage entrance frontage: **1000 6TH ST SW W**. The source block label spans the west-side frontage of the theater at 1101 Sixth Street.
- Previous 32 Wharf internal / promenade / legacy Water Street records remain excluded.
- Total: **53 source records**; never added in audit mode or offered in what-if editing.
- Opposite Sixth Street, nearby residential streets, and unrelated Water Street blocks are unchanged. This does not certify their parking rules.
- Temporary parking does not count as permanent baseline supply; no automatic restoration date is assumed.
- Garages remain a separate reference layer; valet or garage access does not supply street parking.

## Evidence

- Exclusion decisions follow the user’s local observations and explicit instructions.
- [Arena Stage accessibility](https://www.arenastage.org/tickets/plan-your-visit/accessibility/) identifies the main entrance at 1101 Sixth Street and valet access; it supports locating the frontage, not a complete parking-signage survey.
- [Wharf parking information](https://www.wharfdc.com/getting-here/car-parking/) identifies garages and their approaches; it does not certify curb parking.

## Updated math

| Default scope | Previous Wharf correction | Current |
| --- | ---: | ---: |
| All clusters · candidate curb | 3,540.136 km | 3,535.390 km |
| Southwest / Cluster 9 · candidate curb | 70.946 km | 68.019 km |
| Southwest · m / 1,000 residents | 4,338.115 | 4,159.192 |

- Population remains 16,354 in Cluster 9.
- Additional removal: 4.746 km across clusters, including 2.926 km in Cluster 9.
- Combined Wharf/Maine/Arena removal from the highway-free parent: 10,422.281 m inside clusters; source union 10,422.301 m. Difference reflects precision-grid overlays.
- Existing highway and controlled-site exclusions are retained.
- Curb ratio = 1,000 × remaining metres / population.
- Inverse = 100 × population / remaining metres.
- What-if sections rebuilt: 197,032, each at most 25 m, using corrected eligible geometry.
- Prior releases and notebooks 00–08 remain pinned for audit; Notebook 09 verifies current results.
- Remaining citywide curb is still a candidate inventory requiring further eligibility review.

## Reproduce

```sh
python3 parking/src/access.py parking/data/20261213-no-highways parking/data/20261214-sw-frontages parking/data/20261213-no-highways/restricted-sites.geojson parking/data/20261213-no-highways/access-registry.json parking/data/20261213-no-highways/restricted-sites-metadata.json parking/data/20261213-no-highways/restricted-sites-source.json --exclude-highways --exclude-wharf --exclude-southwest-frontage
python3 parking/src/scenario_sections.py parking/data/20261214-sw-frontages parking/data/20261214-sw-frontages/results/scenario-sections-v1.json.gz
python3 parking/src/export_site.py parking/data/20261214-sw-frontages --site-root /path/to/marinertt.github.io
```

- `wharf_exclusions.csv` now covers all 53 Southwest exclusions, with source IDs, reasons, and projected lengths.
- `cluster_access.csv` retains baseline, removed length, corrected totals, and ratios.
- Version 1’s matcher remains unchanged so its archived calculations can be reproduced.
