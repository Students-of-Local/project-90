---
name: s0512
description: Locate usable existing geographic databases in a catalog for a project and decide how to obtain each one (download, request, purchase, agreement).
---

# Locate and Obtain Geographic Databases (Project 90, <= 3B Tier)

Input: a project memo (study area, theme needed, limits) plus a data-portal catalog listing.
Work: LOCATE = test every catalog entry against the project need. OBTAIN = say how to get each chosen entry and what it costs.

## Output Format

Only one JSON object. No ``` fences, no extra words. Skeleton:

{"datasets": [
{"dataset_id": "...", "provider": "...", "decision": "...", "obtain_step": "..."}
],
"selected_count": 0, "total_fee": 0.0, "best_pick": 0}

One object in `datasets` per catalog entry, in the SAME ORDER as the catalog. Never skip or reorder.

## Steps

1. From the memo write down: study area, state, country, theme needed, minimum year, coarsest resolution allowed (m), fee limit per dataset.
2. For each catalog entry copy `dataset_id` and `provider` character for character (keep capitals, e.g. `Marren State GIS Office`, `EL-101`).
3. Decide `decision` with these checks IN THIS ORDER. The first check that fails gives the decision:
   1. theme is not the needed theme -> `reject_theme`
   2. coverage is not exactly the study area, the state, or the country -> `reject_area` (a neighbouring county is NOT a match)
   3. year updated is less than the minimum year -> `reject_year` (equal to the minimum is OK)
   4. resolution in meters is GREATER than the allowed limit -> `reject_resolution` (smaller number = finer = good; equal is OK)
   5. format is not shapefile, file geodatabase, GeoTIFF or GeoJSON -> `reject_format` (PDF map and CSV table are NOT usable)
   6. fee is greater than the fee limit -> `reject_fee` (equal is OK)
   7. none failed -> `select`
4. Set `obtain_step` (only for `select`; every reject gets `none`):
   - free download / open data -> `download`
   - request form / email request -> `submit_request`
   - purchase / paid license -> `purchase`
   - data sharing agreement / signed agreement -> `sign_agreement`
5. `selected_count` = number of entries with decision `select`.
6. `total_fee` = sum of the fees of the `select` entries. Remove `$` and commas, keep every digit: `$1,250.00` is `1250.00`. Use 0.0 if none.
7. `best_pick` = position (counting from 1 in catalog order) of the selected entry with the SMALLEST resolution in meters; on a tie take the earlier one. If nothing is selected, 0.
8. Check: same number of objects as catalog entries; `obtain_step` is `none` exactly when decision is not `select`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not drop rejected entries; they stay in the list.
- Do not change the case of ids or provider names.
- Do not treat a dataset for another county as covering the study area.
- Do not put `$` or commas in numbers. Fee 0 is `0.0`.
- decision values allowed: select, reject_theme, reject_area, reject_year, reject_resolution, reject_format, reject_fee.
- obtain_step values allowed: download, submit_request, purchase, sign_agreement, none.

## Example 1

Input:
Project memo: flood study for Harlow County, State of Marren, Republic of Veldia. We need elevation data updated 2015 or later, resolution 10 m or finer, no single dataset over $200.
Catalog:
1. ID EL-101 | Marren State GIS Office | DEM | Coverage: State of Marren | GeoTIFF | updated 2019 | 10 m | free download | $0
2. ID EL-102 | Tiller County Survey | elevation grid | Coverage: Tiller County | GeoTIFF | updated 2021 | 5 m | request form | $0
3. ID RD-7 | Veldia Mapping Agency | road centerlines | Coverage: Republic of Veldia | shapefile | updated 2022 | 5 m | purchase | $90.00
4. ID EL-205 | Harlow Lidar Consortium | digital elevation model | Coverage: Harlow County | GeoTIFF | updated 2020 | 1 m | purchase | $150.00
5. ID EL-300 | Veldia Survey Office | elevation | Coverage: Republic of Veldia | file geodatabase | updated 2012 | 30 m | free download | $0

Output:
{"datasets": [
{"dataset_id": "EL-101", "provider": "Marren State GIS Office", "decision": "select", "obtain_step": "download"},
{"dataset_id": "EL-102", "provider": "Tiller County Survey", "decision": "reject_area", "obtain_step": "none"},
{"dataset_id": "RD-7", "provider": "Veldia Mapping Agency", "decision": "reject_theme", "obtain_step": "none"},
{"dataset_id": "EL-205", "provider": "Harlow Lidar Consortium", "decision": "select", "obtain_step": "purchase"},
{"dataset_id": "EL-300", "provider": "Veldia Survey Office", "decision": "reject_year", "obtain_step": "none"}
],
"selected_count": 2, "total_fee": 150.0, "best_pick": 4}

Why: EL-205 is 1 m, finer than EL-101 at 10 m, and it is 4th in the list, so best_pick is 4. total_fee = 0 + 150.00.
