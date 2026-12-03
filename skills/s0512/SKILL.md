---
name: s0512
description: Locate catalog geographic databases that fit a project brief and name the action that obtains each one, as strict JSON.
---

# Locate and Obtain Geographic Databases (Project 90, <= 3B Tier)

Input: a project brief (study area, state, country, needed theme, oldest year) and a catalog of candidate geographic datasets.
Output: ONE JSON object. No markdown fences, no extra words.

## Output Format

{"datasets": [{"name": "<title>", "match": "match", "action": "download"}], "match_count": 1}

- One object per catalog entry, in the SAME ORDER as the catalog. Never drop or reorder entries.
- `name`: copy the dataset title character for character (same capitals, same year or version digits).
- `match` is `match` or `no_match`.
- `action` is `download`, `submit_request`, `buy_license` or `none`.
- `match_count`: how many entries have `match` = `match` (a whole number).

## Steps

For EACH catalog entry do these in order:

1. Locate: coverage. The entry's covered area must be exactly one of three names from the brief: the study area, the state, or the country. Any other area (a neighbouring county, a basin, a city) fails.
2. Locate: theme. The entry's theme must be the same theme the brief needs. Phrases that mean the same theme:
   - hydrology: hydrography, streams and rivers
   - land cover: land cover, land use
   - roads: road centerlines, street network
   - elevation: elevation model, DEM
   - parcels: parcel boundaries, cadastral
   - population: census population, demographic counts
3. Locate: year. The entry's release year must be the minimum year or LATER. Equal to the minimum passes (2018 with minimum 2018 passes; 2017 fails).
4. If all three pass, `match` = `match`. If any fails, `match` = `no_match`.
5. Obtain: set `action` from how the catalog says it is obtained, ONLY when `match` is `match`:
   - free download / open data -> `download`
   - request form / data sharing agreement -> `submit_request`
   - paid license / purchase -> `buy_license`
   - restricted / discontinued / not available -> `none`
6. If `match` is `no_match`, `action` is always `none`, whatever the access says.
7. Count the `match` entries and write `match_count`.
8. Re-read: same number of entries as the catalog, same order, names copied exactly.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- A larger area that contains the study area (the state, the country) DOES count. A different area at the same size does NOT.
- `none` for a matching entry means it cannot be obtained (restricted / discontinued / not available). It is not the same as no_match.
- Do not change names: `Valdoria Hydro Atlas` stays `Valdoria Hydro Atlas`.
- Do not use the access type to decide `match`.

## Examples

### Example 1
Input:
Brief: Study area Marlow County, in Orrin State, Valdoria. We need streams and rivers data released 2018 or later.
Catalog:
1. Marlow Streams 2021 - covers Marlow County - hydrography - released 2021 - free download
2. Orrin Statewide Hydrography - covers Orrin State - hydrography - released 2015 - open data
3. Valdoria Hydro Atlas - covers Valdoria - streams and rivers - released 2022 - paid license
4. Marlow Parcels - covers Marlow County - parcel boundaries - released 2023 - request form

Output:
{"datasets": [{"name": "Marlow Streams 2021", "match": "match", "action": "download"}, {"name": "Orrin Statewide Hydrography", "match": "no_match", "action": "none"}, {"name": "Valdoria Hydro Atlas", "match": "match", "action": "buy_license"}, {"name": "Marlow Parcels", "match": "no_match", "action": "none"}], "match_count": 2}

Why: entry 2 is too old (2015 < 2018). Entry 4 has the wrong theme.

### Example 2
Input:
Brief: Study area Tern Valley, Kesh Province, Lorvania. Need a DEM, 2010 or newer.
Catalog:
1. Kesh DEM 2012 - Kesh Province - elevation model - 2012 - data sharing agreement
2. Lorvania Elevation Grid - Lorvania - DEM - 2019 - restricted
3. Pell Basin DEM - Pell Basin - DEM - 2020 - free download

Output:
{"datasets": [{"name": "Kesh DEM 2012", "match": "match", "action": "submit_request"}, {"name": "Lorvania Elevation Grid", "match": "match", "action": "none"}, {"name": "Pell Basin DEM", "match": "no_match", "action": "none"}], "match_count": 2}
