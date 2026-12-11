# Access review: parking curb length

- Current release: `20261210-access-reviewed`.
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

## Reconciliation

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
