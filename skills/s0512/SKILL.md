---
name: s0512
description: Decide, for each dataset in a geographic data catalog, how to obtain it (download, request, purchase) or why to skip it, and output JSON.
---

# Locate and Obtain Geographic Databases (Project 90, <= 3B Tier)

You get a project note (study area, earliest year, budget per dataset) and a
catalog of candidate datasets. For EVERY dataset, in the SAME order as the
catalog, output one decision.

## Output Format

Output ONE JSON object. No ``` fences. No other text.

{"results": [{"name": "<dataset title>", "decision": "<one decision word>"}, ...]}

- Exactly one entry per catalog dataset. Do not skip, merge, sort or add entries.
- `name`: copy the dataset title character for character (same capital letters,
  no numbering, no publisher).
- `decision`: exactly one of these 8 words (lowercase, underscores):
  download_now, request_access, purchase, skip_no_coverage, skip_outdated,
  skip_not_database, skip_restricted, skip_over_budget

## Step 1: Read the project note (once)

- MIN YEAR = the earliest acceptable reference year (e.g. 2018).
- BUDGET = the most we pay for one dataset (e.g. $2,500 means 2500).
  Remove commas and $ and keep every digit: `4,800` = 4800, `12,500` = 12500.

## Step 2: For each dataset read 5 things

The catalog may be a table, numbered lines, or labeled blocks. Fields can be in
any order. Find these:

1. COVERAGE: `Inside project area` = inside. `Outside project area` = outside.
2. YEAR: the four-digit reference year.
3. FORMAT: `PDF map` or `scanned PDF map` = a PDF map. Shapefile, File geodatabase,
   GeoTIFF, CSV points = a real database (fine).
4. ACCESS:
   - `Open download` or `free public download` = open
   - `Request form` or `data request` = request
   - `Fee required` or `paid license` = paid
   - `Restricted` or `agency staff only` = restricted
5. PRICE: the dollar amount (remove commas). Only matters when ACCESS is paid.
   Ignore the price for open, request and restricted datasets.

The publisher name is never used for the decision.

## Step 3: Pick the decision. Go down the list; STOP at the first rule that is true

1. COVERAGE is outside -> skip_no_coverage
2. YEAR is smaller than MIN YEAR -> skip_outdated
   (YEAR equal to MIN YEAR is OK, NOT outdated)
3. FORMAT is a PDF map -> skip_not_database
4. ACCESS is restricted -> skip_restricted
5. ACCESS is paid and PRICE is bigger than BUDGET -> skip_over_budget
   (PRICE equal to BUDGET is OK, NOT over budget)
6. ACCESS is paid (price within budget) -> purchase
7. ACCESS is request -> request_access
8. ACCESS is open -> download_now

Note: `skip_over_budget` means paid AND price above budget. A paid dataset at or
below budget is `purchase`.

## Traps (Do Not Do These)

- Do not reorder datasets. Do not drop datasets that are skipped.
- Do not use any decision word not in the list of 8.
- Do not change the dataset name (no trimming capitals, no adding the year).
- Do not check price for non-paid datasets.
- Do not apply a later rule when an earlier rule is already true
  (an outside-area dataset is skip_no_coverage even if it is also old or restricted).
- No explanation text, no markdown.

## Example 1 (numbered lines)

Input:
Project: Harbor Flood Study, Marlow County. Use data from 2018 or later.
We can pay up to $2,500 for any single dataset.
Catalog:
1. Marlow County Parcels | County Assessor | Shapefile | Inside project area | 2022 | Open download | Price $0
2. Coastal Elevation Lidar | State Geospatial Office | GeoTIFF | Inside project area | 2021 | Fee required | Price $4,800
3. Historic Floodplain Atlas | Archive Unit | scanned PDF map | Inside project area | 2020 | Open download | Price $0
4. Regional Soils Survey | Soil Survey Unit | File geodatabase | Outside project area | 2023 | Open download | Price $0
5. Wetland Inventory | Fish and Wildlife Bureau | CSV points | Inside project area | 2015 | Request form | Price $0
6. Utility Corridors | Water Board | Shapefile | Inside project area | 2022 | Agency staff only | Price $0
7. Tide Gauge Records | Harbor Authority | CSV points | Inside project area | 2019 | Data request | Price $0
8. Marlow Orthophoto | Regional Mapping Co | GeoTIFF | Inside project area | 2018 | Fee required | Price $2,500

Reasoning: MIN YEAR 2018, BUDGET 2500.
1 open, 2022 ok -> download_now. 2 paid, 4800 > 2500 -> skip_over_budget.
3 PDF map -> skip_not_database. 4 outside -> skip_no_coverage.
5 2015 < 2018 -> skip_outdated. 6 restricted -> skip_restricted.
7 request -> request_access. 8 year 2018 ok, paid, 2500 = 2500 -> purchase.

Output:
{"results": [{"name": "Marlow County Parcels", "decision": "download_now"}, {"name": "Coastal Elevation Lidar", "decision": "skip_over_budget"}, {"name": "Historic Floodplain Atlas", "decision": "skip_not_database"}, {"name": "Regional Soils Survey", "decision": "skip_no_coverage"}, {"name": "Wetland Inventory", "decision": "skip_outdated"}, {"name": "Utility Corridors", "decision": "skip_restricted"}, {"name": "Tide Gauge Records", "decision": "request_access"}, {"name": "Marlow Orthophoto", "decision": "purchase"}]}

## Example 2 (labeled blocks)

Input:
Requirement note for the Tern Valley trail survey: reference year must be 2020 or newer; budget cap per dataset is $1,200.

Dataset: Tern Valley Orthophoto
  Publisher: Regional Mapping Co
  Format: GeoTIFF
  Extent: Inside project area
  Reference year: 2020
  Access: paid license, Price $1,350

Dataset: Old Rail Corridors
  Publisher: Transit Archive
  Format: PDF map
  Extent: Outside project area
  Reference year: 2021
  Access: free public download, Price $0

Reasoning: MIN YEAR 2020, BUDGET 1200.
First: paid, 1350 > 1200 -> skip_over_budget.
Second: outside -> skip_no_coverage (rule 1 wins over the PDF rule).

Output:
{"results": [{"name": "Tern Valley Orthophoto", "decision": "skip_over_budget"}, {"name": "Old Rail Corridors", "decision": "skip_no_coverage"}]}
