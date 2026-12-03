---
name: s0274
description: Prepare a raw survey file for analysis - order the records, flag bad ones, adjust values, weight by region - and answer with one JSON object.
---

# Survey Data Preparation (Project 90, <= 3B Tier)

Input: a raw data file (rows: record id, region, value) plus a codebook (valid range,
missing code, adjustment factor, region populations). Output: ONE JSON object.
No ``` fences, no extra words.

## Output Format

{"records":[
{"record_id":"...","status":"ok","sort_position":1,"adjusted_value":0.0,"weight":0.0}
],"groups":[
{"group":"north","valid_count":0,"weight":0.0,"weighted_total":0.0},
{"group":"south","valid_count":0,"weight":0.0,"weighted_total":0.0},
{"group":"east","valid_count":0,"weight":0.0,"weighted_total":0.0}
],"flagged_count":0,"weighted_mean":0.0}

- "records": one entry per data row, SAME order as the file. Never drop or reorder rows.
- "record_id": copy character for character (keep capitals, dashes, letters).
- "groups": always 3 entries, in order north, south, east (lowercase).

## Steps

1. Write the codebook numbers down: valid min, valid max, missing code, factor,
   populations. Remove thousands commas keeping every digit (`1,200` -> `1200`,
   `233,000` -> `233000`).
2. Give each row a status. Test in this order, stop at the first that is true:
   - `duplicate`: the same record id appeared on an EARLIER row (the later row is flagged;
     the earlier row is judged on its own).
   - `missing`: value equals the missing code.
   - `out_of_range`: value is below valid min or above valid max. A value equal to
     min or max is fine.
   - `ok`: none of the above.
3. Adjust: for `ok` rows, adjusted_value = value x factor, rounded to 2 decimals.
   For other rows adjusted_value = 0 and weight = 0.
4. Region counts: valid_count = number of `ok` rows in that region.
5. Weight: region weight = region population / valid_count, rounded to 4 decimals.
   If valid_count is 0, weight = 0. Every `ok` row gets its region weight.
6. weighted_total (per region) = (sum of that region's adjusted_values) x population /
   valid_count, rounded to 2 decimals. If valid_count is 0 it is 0.
7. sort_position: list all rows (any status) region by region: all north rows first, then
   south, then east; inside a region keep file order. Number that list 1,2,3...
   Each row gets its own number; the numbers use 1..N once each.
8. flagged_count = rows whose status is not `ok`.
9. weighted_mean = (north total + south total + east total) / (sum of populations of the
   regions whose valid_count is above 0), rounded to 2 decimals. If no region has ok rows, 0.
10. Check: every row present, valid_count values add up to the number of `ok` rows,
    JSON is valid, numbers are plain (no commas, no quotes).

## Traps (Do Not Do These)

- `missing` and `out_of_range` are different: -999 (the missing code) is `missing`.
- A repeated id is `duplicate` even if its value is fine. The first one stays `ok`.
- `out_of_range` here means strictly outside the range; the endpoints are `ok`.
- Do not drop bad rows from "records"; give them 0 and 0.
- Do not use the raw value in weighted_total; use the adjusted values.
- Do not change record ids or region spelling.

## Example

Input:
Harbor Supply Co weekly spend survey. Codebook: valid range 10 to 200; missing code -999;
multiply valid values by 1.10. Population: North 1,200; South 800; East 500.
Rows (id, region, value):
HS-001 North 50 / HS-002 South 120 / HS-003 North -999 / HS-004 East 80 /
HS-005 South 300 / HS-006 North 70 / HS-004 East 90 / HS-007 South 100

Work: HS-003 missing; HS-005 out_of_range (300 > 200); second HS-004 duplicate.
North ok: HS-001, HS-006 -> weight 1200/2 = 600, sum 55+77 = 132, total 132 x 600 = 79200.
South ok: HS-002, HS-007 -> weight 400, sum 132+110 = 242, total 96800.
East ok: first HS-004 -> weight 500, total 88 x 500 = 44000.
Mean = 220000 / 2500 = 88. Order: north rows 1-3, south rows 4-6, east rows 7-8.

Output:
{"records":[
{"record_id":"HS-001","status":"ok","sort_position":1,"adjusted_value":55.0,"weight":600.0},
{"record_id":"HS-002","status":"ok","sort_position":4,"adjusted_value":132.0,"weight":400.0},
{"record_id":"HS-003","status":"missing","sort_position":2,"adjusted_value":0,"weight":0},
{"record_id":"HS-004","status":"ok","sort_position":7,"adjusted_value":88.0,"weight":500.0},
{"record_id":"HS-005","status":"out_of_range","sort_position":5,"adjusted_value":0,"weight":0},
{"record_id":"HS-006","status":"ok","sort_position":3,"adjusted_value":77.0,"weight":600.0},
{"record_id":"HS-004","status":"duplicate","sort_position":8,"adjusted_value":0,"weight":0},
{"record_id":"HS-007","status":"ok","sort_position":6,"adjusted_value":110.0,"weight":400.0}
],"groups":[
{"group":"north","valid_count":2,"weight":600.0,"weighted_total":79200.0},
{"group":"south","valid_count":2,"weight":400.0,"weighted_total":96800.0},
{"group":"east","valid_count":1,"weight":500.0,"weighted_total":44000.0}
],"flagged_count":3,"weighted_mean":88.0}
