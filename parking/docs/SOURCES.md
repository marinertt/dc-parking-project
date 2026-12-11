# Parking sources and frozen snapshot

- [DDOT parking blockfaces](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_Parking_WebMercator/MapServer/0): `PARKING_SPACES`, address side, generalized policy, RPP zone.
- [DDOT parking meters](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_Parking_WebMercator/MapServer/76): assets and reported quantities; overlapping curb scope.
- [Active parking-facility licenses](https://maps2.dcgis.dc.gov/dcgis/rest/services/FEEDS/DCRA/MapServer/0): exact predicate in manifest; administrative leads.
- [DC MAR](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Location_WebMercator/MapServer/0): exact MAR_ID geometry lookup for license records.
- [Planning clusters](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Administrative_Other_Boundaries_WebMercator/MapServer/17): stable planning geography; DC has no official neighborhood boundaries.
- [2020 Census blocks](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Demographic_WebMercator/MapServer/0): `GEOID`, `POP100`.
- [RPP centerlines](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_Parking_WebMercator/MapServer/79): administrative lane/side evidence; not stalls.
- [Independent Census population benchmark](https://www2.census.gov/programs-surveys/decennial/2020/data/apportionment/apportionment-2020-table02.pdf).

## Frozen downloads

- [Raw selected source records + metadata ZIP](https://www.sparktacus.io/dc-transit/parking/snapshots/20261210-source-audit/source-data.zip).
- [Source manifest](https://www.sparktacus.io/dc-transit/parking/snapshots/20261210-source-audit/manifest.json).
- [Verification results](https://www.sparktacus.io/dc-transit/parking/snapshots/20261210-source-audit/verification.json).
- Exact source fields and predicates in `src/collect.py` and manifest.
- Archive SHA-256 in `src/paths.py`; notebook 00 verifies it before extraction.
- Government source attribution retained; preserve the individual source terms and metadata when redistributing.
- Leaflet 1.9.4 BSD license retained on the website.
- No Google / reservation-provider data copied into this production snapshot.
- Original Google, permit, operator, and booking notes are historical leads; not verified capacity claims here.

## Access-reviewed update

- Current default excludes controlled and unresolved installation segments.
- [Access method, reconciliation, evidence, and limits](ACCESS.md).
- Full cluster population is retained; remaining curb is not certified unrestricted.
