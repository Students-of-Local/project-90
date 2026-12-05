---
name: s0512
description: Screen a portal's search listing against a geographer's data request, then name how to obtain each fitting geographic database. Output one JSON object.
---

# Locate and Obtain Geographic Databases (Project 90, <= 3B Tier)

The input has two parts: (1) a data request with the study area, the parent area, the theme, the minimum year and the coarsest scale; (2) a search listing of candidate databases. You decide which listed databases fit (locate) and say how each fitting one is gotten (obtain).

## Output Format

Print ONE JSON object. No ``` fences, no extra words.

{"search_outcome": "sources_found", "suitable_count": 2, "results": [
  {"title": "...", "access_point": "...", "fit": "...", "obtain_route": "..."}
]}

- `results` has ONE entry for EVERY listed database, in the same order as the listing. Never skip, merge or reorder.
- `title` and `access_point`: copy character for character from the listing, keeping capital letters (`Harbor Point Cadastral Fabric`, `Land Records Desk, Harbor Point Town Hall`).
- `suitable_count` = number of entries whose fit is `suitable`.
- `search_outcome` = `sources_found` if suitable_count is 1 or more, else `none_suitable`.

## Steps

1. From the request write down: study area, parent area, theme, minimum year (N), coarsest scale (1:M, keep only M).
2. For each listed database read: theme, coverage, year, scale 1:S (keep S), format, access, status.
3. Set `fit` by trying the rules IN THIS ORDER. Stop at the first rule that is true:
   1. status says retired / withdrawn / archived -> `retired`
   2. theme is not the requested theme -> `wrong_theme`
   3. coverage is NOT exactly the study area name AND NOT exactly the parent area name -> `wrong_area`
   4. year is smaller than N -> `too_old`
   5. S is bigger than M -> `too_coarse`
   6. format is a PDF map -> `no_gis_format`
   7. none of the above -> `suitable`
4. Set `obtain_route`:
   - fit is not `suitable` -> `none`
   - fit is `suitable` -> from the access wording:
     - open / direct / free download -> `open_download`
     - web service / REST API / API endpoint -> `api_service`
     - request form / order form / by request -> `request_form`
     - paid license / fee-based / purchase -> `paid_license`
     - data sharing agreement / signed agreement / MOU -> `agreement_required`
5. Count suitable entries, set suitable_count and search_outcome.
6. Print the JSON.

## Rule details (read twice)

- Rule 3 is exact-name matching. A neighbouring county, a bigger country, or a region with another name is `wrong_area`, even if it sounds like it might cover the study area. Only the study area name or the parent area name passes.
- Rule 4: a year EQUAL to N passes. 2015 with N=2015 is fine; 2014 is `too_old`.
- Rule 5: bigger number = coarser map. S equal to M passes. 1:24000 with M=24000 is fine; 1:50000 with M=24000 is `too_coarse`. A small S such as 1:5000 is fine.
- Remove separators from scales: 1:24,000 is 24000. Keep every digit.
- Rule 6 only fires for PDF maps. Shapefile, GeoPackage, file geodatabase, GeoTIFF and CSV with X/Y are all GIS formats.
- Rules are checked in order: a retired database is `retired` even if its theme is also wrong.
- Theme wording: "streams and lakes" = hydrography; "cadastral" = parcels; "DEM" = elevation; "street network" = roads.
- The field value is lowercase with underscores exactly as written above, never the listing's words.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop entries that are not suitable; they get their fit value and `none`.
- Do not use any fit or route word other than those listed.
- Do not change titles or access points (no added quotes, no lowercase, no shortening).
- Do not mark a database suitable only because it is free or recent; check all seven rules.

## Example

Input:
Data Request DR-14, Marlow County Floodplain Study. We need streams and lakes (hydrography) for Marlow County, which sits in Tessen State. Reference year 2015 or newer, scale 1:24,000 or finer, GIS formats only.

Portal search results:
1. Tessen Hydro Layers 2019 | Tessen Dept of Natural Resources | hydrography | covers Tessen State | 2019 | 1:24,000 | file geodatabase | free download at https://gis.tessen.example/hydro | current
2. Marlow Creek Survey Atlas | Marlow County Surveyor | hydrography | covers Marlow County | 2012 | 1:12,000 | shapefile | by request, Surveyor Office, Marlow County Annex | current
3. Orrin County Streams | Orrin County GIS | hydrography | covers Orrin County | 2020 | 1:24,000 | shapefile | free download at https://maps.orrin.example/streams | current
4. National Hydro Overview | Federal Mapping Bureau | hydrography | covers Tessen State | 2022 | 1:100,000 | GeoPackage | REST API at https://fmb.example/hydro-overview | current
5. Marlow Lidar Flow Lines | Marlow County Surveyor | hydrography | covers Marlow County | 2021 | 1:5,000 | GeoPackage | request form, Surveyor Office, Marlow County Annex | current

Working: 1 passes all rules, open download. 2: year 2012 < 2015 -> too_old. 3: Orrin County is not Marlow County or Tessen State -> wrong_area. 4: 100000 > 24000 -> too_coarse. 5 passes, request form.

Output:
{"search_outcome": "sources_found", "suitable_count": 2, "results": [
{"title": "Tessen Hydro Layers 2019", "access_point": "https://gis.tessen.example/hydro", "fit": "suitable", "obtain_route": "open_download"},
{"title": "Marlow Creek Survey Atlas", "access_point": "Surveyor Office, Marlow County Annex", "fit": "too_old", "obtain_route": "none"},
{"title": "Orrin County Streams", "access_point": "https://maps.orrin.example/streams", "fit": "wrong_area", "obtain_route": "none"},
{"title": "National Hydro Overview", "access_point": "https://fmb.example/hydro-overview", "fit": "too_coarse", "obtain_route": "none"},
{"title": "Marlow Lidar Flow Lines", "access_point": "Surveyor Office, Marlow County Annex", "fit": "suitable", "obtain_route": "request_form"}
]}

## Example 2 (nothing suitable)

Request: parcels for Harbor Point Township (Calder Province), 2018 or newer, 1:10,000 or finer. Listing: 1. Harbor Point Parcels 2016 | retired | 2. Calder Province Parcel Index | PDF map.
Result: entry 1 fit `retired`, entry 2 fit `no_gis_format`, both route `none`, suitable_count 0, search_outcome `none_suitable`.
