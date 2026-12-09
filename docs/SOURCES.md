# Data sources & reuse


- [DDOT blockface geometry](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/164)
- [DDOT roadway block labels and measures](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Transportation_WebMercator/MapServer/163)
- [DC Existing Land Use parcels](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Planning_Landuse_and_Zoning_WebMercator/MapServer/4)
- [DC MAR address housing-unit counts](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Location_WebMercator/MapServer/0)
- [2020 Census blocks, housing, population and group quarters](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Demographic_WebMercator/MapServer/0)
- [Official ACS table-based summary files](https://www.census.gov/programs-surveys/acs/data/summary-file.html), tables B25002 and B25008, 2020–2024 five-year estimates
- [WMATA developer resources and data terms](https://www.wmata.com/about/developers.html)
- [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright), via the [public Overpass API](https://overpass-api.de/)
- [Leaflet 1.9.4](https://leafletjs.com/), BSD 2-Clause; included license at `assets/LEAFLET-LICENSE.txt`

The OSM-derived graph and access distances are based on ODbL data. Retain attribution and applicable ODbL obligations when distributing this derived data. The input download script and saved snapshot manifest identify the source area, query and timestamp.

- Public aggregate snapshot: https://www.sparktacus.io/dc-transit/data.json.gz
- Dates and demographic metadata: https://www.sparktacus.io/dc-transit/snapshot.json
- Published derived access data: retain the applicable ODbL terms and source attribution.
- Raw housing/address inputs are excluded from public map deployment.
