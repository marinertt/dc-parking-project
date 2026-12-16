# Prepared sign / curb data downloads

- Entry page: `parking/web/data-downloads.html`.
- Static API manifest: `parking/web/api/v1/manifest.json`.
- Field definitions: `parking/web/api/v1/schema.json`.
- Dataset URLs are relative to the manifest directory and point to a versioned release.
- JSON/GeoJSON/CSV gzip files have SHA-256 hashes, record counts, formats and byte sizes in the manifest.

## Record-level datasets

- Prepared signs, GeoJSON: points, original IDs, raw numeric SIDE, decoded arrows/schedules, categories, resolved native route side and zone links.
- Prepared signs, CSV: all original/classified fields unchanged, plus `prepared_` side/link columns. Arrays use JSON inside cells.
- Prepared street faces: current face/route/side groups with curb-zone IDs and sign IDs. Geometry stays on individual native curb zones.
- Prepared curb zones: full native geometry, route measures, side, schedules, source IDs, matched/unmatched sign references and review flags.
- Sign-zone link CSV: exact native relationships within matching block-face/route scope.
- Modeled curb sections: the map's shared baseline sections, covering zone IDs, category memberships and per-geography apportioned lengths. No local what-if edits.
- Original uploaded sign ZIP: unchanged citywide and ANC6D CSVs plus source README.
- Separate reference files: stale-generation native block-face attributes, unresolved segmented sections, NoZone sections and sign-code crosswalk.

## Street-side meaning and known limits

- `street_side` means left/right relative to native road route direction. No north/south/east/west assignment is claimed.
- Keep the original numeric SIDE and sign-face arrow distinct. Neither is blindly converted into route side.
- Read native block-face Side only when both block-face and route IDs match; corroborate against exact sign-to-zone joins.
- Conflicting native sides stay null with conflict flags. No match stays null/unknown. No nearest-point assignments.
- This snapshot: 114,657 signs resolve from exact native curb-zone links; 6,599 remain unknown. All 121,256 sign records are retained, including 3 null prepared geometries.
- Native block-face attribute keys do not match the current generation here. Prepared face groups and curb-zone links are the usable current relationships; native attributes remain a clearly labeled separate reference.
- Source sign ANC/ward tags are retained, not recomputed geographic assignments. Modeled sections provide the map's clipped geography allocations.
- Full raw/prepared source exports retain restricted sites and records outside model coverage. Only modeled-section data has the reviewed map exclusion masks applied.
- Prepared records are not surveyed curb capacity or current legal parking permission.

## Rebuild

```sh
python3 parking/src/export_prepared_api.py . parking/web/api/v1
python3 parking/src/verify_prepared_api.py .
```

- Requires frozen classified signs, native tables, prepared curb categories and the current explorer model.
- The release fingerprint includes input manifests, the model hash and exporter code hash.
- Deterministic gzip datasets are discoverable from the stable manifest; original ZIP bytes are copied unchanged.
- The exporter preserves original CSV fields and emits no credentials or local config.
- Export the `parking/web/` tree through the existing site publisher; no server-side API process is needed.
- Current preview is local until the repository/site changes are pushed and deployed.

- Browser check: `NODE_PATH=/path/to/node_modules SITE_BASE_URL=http://127.0.0.1:8771 node parking/tests/prepared-data-api.browser.cjs`.

## Short public download address

- Entry page: `https://sparktacus.io/parking/raw-labeled-curb-data/`.
- Direct labeled-sign CSV: `/parking/raw-labeled-curb-data/signs.csv.gz`.
- Direct sign points: `/parking/raw-labeled-curb-data/signs.geojson.gz`.
- Direct curb geometry/rules: `/parking/raw-labeled-curb-data/curb-zones.geojson.gz`.
- Additional current face/link/section files, original ZIP and field guide are listed by `/parking/raw-labeled-curb-data/manifest.json`.
- The extensionless address serves a small download page; listed file URLs return data directly.
- The manifest records the frozen release and hashes; clients refreshing data can append `?v=<release>` to avoid stale file caches.
- The short entry is published independently from the map prototype. Future full site exports refresh it from the same verified API datasets.

```sh
python3 parking/src/export_short_data_path.py . /path/to/site-checkout
```
