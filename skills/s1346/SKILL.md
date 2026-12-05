---
name: s1346
description: Find each tower work order's site in a mapping-software site export and report its coordinates, record state and road access as JSON.
---

# Locate Tower Sites With Mapping Data (Project 90, <= 3B Tier)

The input has two parts: (1) a list of work orders, each naming a tower site ID, and
(2) the tower-site layer exported from mapping software (one row per site: site ID,
name, latitude, longitude, record state, road access). For every work order, locate
its site in the export and report where it is.

## Output Format

Output ONLY one JSON object. No ``` fences, no extra words.

{"results": [
  {"work_order_no": "...", "match": "found", "latitude": 0.0, "longitude": 0.0, "record_state": "active", "access": "paved"}
]}

One entry per work order, in the same order as the work orders appear in the input.

## Steps

1. List the work orders top to bottom. For each, copy `work_order_no` character for
   character (keep prefix, dashes, capitals).
2. Take that work order's SITE ID (like `TWR-0412`). Ignore the informal site name on
   the ticket. The name is NOT used for matching.
3. Search the map export rows for a row with the SAME site ID: same letters, same dashes,
   same digits including leading zeros. Capital or small letters do not matter.
   `TWR-0412` is not `TWR-412` and not `TWR-0413`. A near match is NOT a match.
4. If a row has that site ID, set `match` to `found` and copy from THAT row only:
   - `latitude` and `longitude`: the numbers exactly as written. Keep the minus sign
     and every digit. Do not round. Do not swap the two numbers.
   - `record_state`: one of `active`, `decommissioned`, `pending` (see below).
   - `access`: one of `paved`, `gravel`, `trail_4wd` (see below).
5. If no row has that site ID, write exactly:
   `"match": "not_in_map", "latitude": 0.0, "longitude": 0.0, "record_state": "not_found", "access": "not_found"`
6. Check: number of results = number of work orders; every found coordinate appears
   in the export on the row with that site ID.

## Enum rules

- match `found`: the site ID is in the export. This is true even when the site is
  decommissioned. `not_in_map`: the site ID is in no export row.
- record_state `active`: row says ACTIVE or in service.
- record_state `decommissioned`: row says DECOMMISSIONED or removed from service.
  The row still counts as found; report its coordinates.
- record_state `pending`: row says PENDING or under construction.
- record_state `not_found`: only with `not_in_map`.
- access `paved`: paved road or asphalt. `gravel`: gravel road or graded gravel.
  `trail_4wd`: 4WD trail or four-wheel-drive trail.
- access `not_found`: only with `not_in_map`.

## Traps (Do Not Do These)

- Do not match by site name. Two sites can have similar names (`Pine Ridge` and
  `Pine Ridge North`); only the ID decides.
- Do not use the coordinates of a neighbouring row.
- Do not guess coordinates for a missing site. Use 0.0 and `not_in_map`.
- Do not drop decommissioned sites. Do not reorder work orders.
- Do not round, add degree signs, or write coordinates as text. Longitude west of
  Greenwich keeps its minus sign.
- Do not add keys other than the six shown.

## Example

Input:
DISPATCH QUEUE
WO-24-0187 | Site TWR-0412 (Pine Ridge) | Replace sector antenna on face B
WO-24-0188 | Site TWR-0999 (Cold Creek) | Line sweep and tower light check
WO-24-0190 | Site TWR-0077 (Old Mill) | Remove leftover cabling

MAP EXPORT: TowerSites layer
site_id | name | lat | lon | state | access
TWR-0033 | Harbor Point | 41.20871 | -73.51234 | ACTIVE | paved road
TWR-0412 | Pine Ridge North | 41.35502 | -73.80417 | ACTIVE | gravel road
TWR-0077 | Old Mill Road | 41.11936 | -73.66008 | DECOMMISSIONED | 4WD trail

Output:
{"results": [{"work_order_no": "WO-24-0187", "match": "found", "latitude": 41.35502, "longitude": -73.80417, "record_state": "active", "access": "gravel"}, {"work_order_no": "WO-24-0188", "match": "not_in_map", "latitude": 0.0, "longitude": 0.0, "record_state": "not_found", "access": "not_found"}, {"work_order_no": "WO-24-0190", "match": "found", "latitude": 41.11936, "longitude": -73.66008, "record_state": "decommissioned", "access": "trail_4wd"}]}

Why: TWR-0412 matched its own row, not the name. TWR-0999 is in no row. TWR-0077 is
found although it is decommissioned.

## If the checker prints FIX:

Read each FIX line, correct only that item, and print the whole JSON object again.
