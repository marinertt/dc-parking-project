# Access review: parking curb length

- Current release: `20261210-access-expanded`.
- Default numerator: mapped curb length **outside the reviewed installation masks**.
- This is not certification that every remaining curb is publicly accessible or legally parkable.
- Population denominator: full 2020 planning-cluster residents; on-site residents have not been subtracted.

## Geometry and calculations

- Source: [DC GIS Military Bases, layer 11](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Property_and_Land/MapServer/11).
- Nine installation footprints; downloaded December 10, 2026. Published feature edit dates are from 2022; boundaries may need updating.
- Six documented access-controlled sites: Fort McNair, Joint Base Anacostia–Bolling, Washington Navy Yard, Naval Research Laboratory, Coast Guard Headquarters, Armed Forces Retirement Home.
- Three unresolved sites excluded pending review: Nebraska Avenue Complex, Naval Observatory, Marine Barracks Washington. Boundary presence alone is not proof of current closure.
- Confirmed site interiors: polygon buffered inward by 1 metre → restricted.
- Within 1 metre of a confirmed boundary → unresolved access; excludes uncertain perimeter segments without declaring adjacent streets closed.
- Unresolved installations: entire footprint plus 1 metre → unresolved access.
- Intersect each original curb side with these masks in EPSG:26985; keep the prior 0.001-metre topology grid, cluster assignment, and duplicate union rules.
- Remaining geometry → candidate length, labeled “outside reviewed sites.”
- Default ratio = 1,000 × candidate curb metres / full cluster residents.
- Existing evidence filters apply within the selected access scope.
- Advanced **Include excluded-site curbs · audit view** restores the original inventory; dashed charcoal identifies excluded fragments.
- No conversion to parking spaces; no occupancy, vacancy, or observed competition estimate.

## Original nine-installation reconciliation

| Scope | All mapped curb | Outside reviewed sites | Restricted | Unresolved access |
| --- | ---: | ---: | ---: | ---: |
| All clusters | 3,795.325 km | 3,658.345 km | 129.616 km | 7.364 km |
| Cluster 9 / Southwest | 96.919 km | 87.233 km | 9.567 km | 0.119 km |

- Southwest ratio: 5,926 → 5,334 curb metres / 1,000 residents; denominator remains 16,354.
- Six source sides along the 1200–1400 blocks of Fourth Street SW remain included: 979.212 metres.
- Partition residual citywide: approximately 0.000009 m; tiny overlay rounding is retained in verification output.
- Neutral gray / buff site footprints distinguish excluded areas from the severity scale. Water remains light cyan.

## Evidence and limits

- Site-specific access URLs, review status, rationale, and review date: `access-registry.json` in the published source downloads.
- [Fort McNair access](https://home.army.mil/jbmhh/teamJBMHH/about/Base/access-gate-info): visitor vetting and authorized access; internal curb is not general neighborhood parking.
- Visitor passes, sponsorship, public events, and resident access do not make internal curb generally available.
- Other private campuses, gated roads, embassies, temporary security closures, and source omissions still need review.
- Time limits, permits, loading zones, and driveways remain separate limitations.
- Exact boundaries, registry, source metadata, provenance, and SHA-256 hashes are frozen in the new source ZIP and manifest.
- `cluster_access.csv`: neighborhood reconciliation. `curb_access.csv`: each split source record with access status and site IDs. Fragment lengths may overlap across duplicate source records; aggregate totals use the union.

## Reproduce

```sh
python3 parking/src/access.py parking/data/20261210-curb-length parking/data/20261210-access-reviewed parking/data/access-20261210/military.geojson parking/data/access-20261210/registry.json parking/data/access-20261210/military-metadata.json parking/data/access-20261210/provenance.json
python3 parking/src/export_site.py parking/data/20261210-access-reviewed --site-root /path/to/marinertt.github.io
```

- Notebook 04 verifies pinned inputs, reconciliation, Southwest changes, and Fourth Street retention.
- Earlier count and length releases remain available for audit; they do not apply this access exclusion.

## Expanded road review

- Twelve reviewed entries: nine installation footprints plus three source-record rules.
- `expand_access.py` pins the existing DDOT source hash and original boundary hashes; selects exact source IDs using the recorded street/block labels.
- White House: 18 sides on Executive Avenues, Hamilton Place, 1600 State Place, and the 1500/1600 blocks of E Street and Pennsylvania Avenue. The 1700 State Place sides remain outside this rule.
- Evidence: [2026 White House environmental assessment, traffic section](https://www.ncpc.gov/files/projects/2026/8733_East_Wing_Modernization_Project_NPS_EA_Mar2026.pdf), plus [NPS closure notice](https://www.nps.gov/whho/learn/management/temporary-area-closures.htm) for E Street. E Street closure evidence is dated; recheck when refreshing the snapshot.
- Blue Plains: 24 sides on named internal process roads: Aeration, Electric, Maintenance, North South, Operations, Perimeter East/North/South/West, Solids, West Primary. No blanket Blue Plains Drive exclusion; nearby approach roads remain under their existing classification.
- Evidence: [DC Water engineering report, Security section](https://www.dcwater.com/sites/default/files/Engineering_Feasibility_Report_FY2013.pdf), describing clearance at plant gates. Historical evidence; current access should be rechecked periodically.
- Capitol: two `CAPITOL PLZ SE` inventory sides are **unresolved**, excluded pending geometry/field verification. [Regulation 16.7.20](https://www.uscp.gov/sites/evo-subsites/www.uscp.gov/files/evo-media-document/uscp-traffic-regulations-effective-03.14.2025.pdf) restricts the center of East Front Plaza, but the inventory labels alone do not prove these two lines lie in that center. Nearby Capitol Hill streets are not blanket-excluded.
- Road-rule masks: 3-metre corridors for display only. Classifications use exact source IDs, so corridors cannot remove neighboring curb or erase a street by proximity.
- Output ledger includes both status and matched site IDs. Road-rule IDs override the geographic installation mask for those selected records.
- Current ratios retain full population. Southwest and Fourth Street results are unchanged from the first access-reviewed release.
- This is an expanding registry, not a complete inventory of DC private roads. Reservoirs, correctional campuses, and other gated sites need reliable boundaries and access evidence before additional claims.

```sh
python3 parking/src/expand_access.py parking/data/20261210-access-reviewed parking/data/access-expanded-20261210
python3 parking/src/access.py parking/data/20261210-curb-length parking/data/20261210-access-expanded parking/data/access-expanded-20261210/restricted-sites.geojson parking/data/access-expanded-20261210/access-registry.json parking/data/access-expanded-20261210/restricted-sites-metadata.json parking/data/access-expanded-20261210/restricted-sites-source.json
python3 parking/src/export_site.py parking/data/20261210-access-expanded --site-root /path/to/marinertt.github.io
```

### Expanded release totals

- Outside reviewed scope: **3,642.399 km**.
- Restricted: **145.429 km**; unresolved access: **7.498 km**.
- Additional default exclusion versus the nine-installation review: **15.946 km**.
- Eight restricted and four unresolved registry entries; 44 selected road records.
- Individual records can split across clusters; regression checks count distinct source IDs.

## Highway correction · December 13, 2026

- Current release: `20261213-no-highways`; supersedes the highway-inflated totals in the December 10 releases.
- Named interstate, freeway, expressway, highway edges are excluded from the numerator, displayed curb records, audit-view supply, and selectable what-if sections.
- Raw source records remain in the source archive; `highway_exclusions.csv` records removed IDs and measured source lengths. Source record lengths can overlap; supply changes use unions.
- Recompute area lengths and both ratios with unchanged population; rebuild what-if geometry from eligible curb.
- Street-name rule: whole-word `INTERSTATE`, `FWY`, `FREEWAY`, `EXPRESSWAY`, `HWY`, `HIGHWAY`. This covers I-295, I-395, I-66, I-695, source-labeled I-95, Anacostia Freeway, and Whitehurst Freeway.
- Parkway names are not blanket-excluded: some are ordinary residential streets. Unnamed/mislabeled ramps and other non-parkable roads still need separate verification.
- Earlier notebooks/releases remain historical; Notebook 07 verifies this correction.

### Corrected totals

- Named highway source records excluded: **20**, representing **96.842 km** of unioned source geometry, including outside cluster boundaries.
- Inside clusters: **96.586 km** removed from parking supply.
- Default outside-reviewed-site supply: **3,545.813 km**, previously 3,642.399 km.
- Southwest default: **76.622 km**, previously 87.233 km; ratio **4,685.227 m / 1,000 residents**, population still 16,354.
- Both sides of the 1200–1400 Fourth Street SW blocks remain: 979.212 m.

```sh
python3 parking/src/access.py parking/data/20261210-curb-length parking/data/20261213-no-highways parking/data/20261210-access-expanded/restricted-sites.geojson parking/data/20261210-access-expanded/access-registry.json parking/data/20261210-access-expanded/restricted-sites-metadata.json parking/data/20261210-access-expanded/restricted-sites-source.json --exclude-highways
python3 parking/src/scenario_sections.py parking/data/20261213-no-highways parking/data/20261213-no-highways/results/scenario-sections-v1.json.gz
python3 parking/src/export_site.py parking/data/20261213-no-highways --site-root /path/to/marinertt.github.io
```

## Wharf correction · December 14, 2026

- [Current Wharf exclusion scope and evidence](WHARF.md).
- Current eligible default supply excludes these records in normal, audit, and what-if modes.

## Current Southwest correction

- [Both Maine Avenue sides, Arena Stage frontage, and temporary curb exclusions](SOUTHWEST_FRONTAGES.md).

## Current bridge policy

- [South Capitol corridor, bridge-footprint clipping, and grade uncertainty](BRIDGES.md).
