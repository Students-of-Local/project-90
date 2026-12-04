---
name: s0274
description: Clean and weight a raw survey data file using its codebook; output one JSON record per raw row.
---

# Prepare Survey Data: organize, check, adjust, weight (Project 90, <= 3B Tier)

The input is a raw data file (rows of id, region, value) plus a codebook (valid range, missing code,
replacement value, region population totals). The rows may be CSV lines, a pipe table, or `key=value`
lines, and the columns may be in any order. The rules below are the same for every layout.

## Output Format

Only one JSON object. No ``` fences, no extra words. One record per raw row, in the SAME ORDER as the
raw rows (never sorted, never dropped):

{"records": [{"record_id": "HS-01", "sort_position": 4, "status": "ok", "adjusted_value": 38, "weight": 300.0}]}

Keys of each record, exactly these five: record_id, sort_position, status, adjusted_value, weight.

## Steps

1. Read the codebook. Write down: valid_min, valid_max, missing code, replacement (fill) value, and the
   population of each region. Remove thousands commas: `48,200` becomes `48200` (keep every digit).
2. List every raw row in file order as: id, region, value. Copy the id character for character
   (capitals, hyphens, zeros). Write the region in lowercase: east, north, south or west.
   Keep a minus sign on values like -9.
3. Give each row a status, going down the rows in order. Use the FIRST rule that fits:
   - `duplicate`: the same id text already appeared on an EARLIER row. (The earlier row itself is judged
     on its own; only the later repeats are duplicates.)
   - `missing`: value is exactly the missing code. Do this check BEFORE the range check, even if the
     missing code looks like it is in or out of range.
   - `out_of_range`: value is below valid_min or above valid_max. A value equal to valid_min or
     valid_max is NOT out of range.
   - `ok`: anything else.
4. adjusted_value:
   - ok: the value itself.
   - missing: the fill value from the codebook.
   - out_of_range: valid_min if the value is below it, valid_max if the value is above it.
   - duplicate: 0.
5. weight. Per region, count the rows whose status is NOT duplicate (missing and out_of_range rows
   DO count). weight = region population / that count, rounded to 2 decimals. Every non-duplicate row
   of a region gets the same weight. A duplicate row gets weight 0.
6. sort_position: put the rows in this region order: east, then north, then south, then west. Inside a
   region keep file order. Number them 1, 2, 3, ... n (duplicates get a number too). Each row's
   sort_position is its number. The output list itself stays in file order.
7. Write the JSON. Number of output records = number of raw rows.

## Traps (Do Not Do These)

- Do not reorder or drop rows (not even duplicates). Order is shown only by sort_position.
- Do not count duplicate rows when counting a region's rows for the weight.
- Do not drop missing or out_of_range rows from the count; they are kept and adjusted.
- Do not use the codebook's region order for sort_position; always east, north, south, west.
- Do not change an id (`hs-01` is not `HS-01`; ids that differ in case are different ids).
- Do not put quotes around numbers. status is one of: ok, duplicate, missing, out_of_range.
- Region names in the input may be capitalized or ALL CAPS; the output has no region field anyway.
- Population is a count of people for the region, not a percent. Never divide by the total rows.

## Example

Input:
Harbor Supply Co staff hours survey, raw export
Codebook: hours worked per week, valid 0 to 60. Code -9 means no answer; replace with 40 when adjusting.
Population by region: East 1,200; North 900.
id,region,hours
HS-01,North,38
HS-02,East,-9
HS-03,North,72
HS-04,East,45
HS-02,East,41
HS-05,North,30

Work:
- Codebook: min 0, max 60, missing -9, fill 40, east 1200, north 900.
- Statuses: HS-01 ok; HS-02 missing; HS-03 out_of_range (72 > 60); HS-04 ok; second HS-02 duplicate; HS-05 ok.
- Adjusted: 38, 40, 60, 45, 0, 30.
- Kept counts: east rows HS-02, HS-04 = 2 (the duplicate not counted), so weight 1200/2 = 600.00.
  north rows HS-01, HS-03, HS-05 = 3, so weight 900/3 = 300.00.
- Order: east rows first (HS-02, HS-04, HS-02 dup) = positions 1, 2, 3; then north rows
  (HS-01, HS-03, HS-05) = positions 4, 5, 6.

Output:
{"records": [{"record_id": "HS-01", "sort_position": 4, "status": "ok", "adjusted_value": 38, "weight": 300.0}, {"record_id": "HS-02", "sort_position": 1, "status": "missing", "adjusted_value": 40, "weight": 600.0}, {"record_id": "HS-03", "sort_position": 5, "status": "out_of_range", "adjusted_value": 60, "weight": 300.0}, {"record_id": "HS-04", "sort_position": 2, "status": "ok", "adjusted_value": 45, "weight": 600.0}, {"record_id": "HS-02", "sort_position": 3, "status": "duplicate", "adjusted_value": 0, "weight": 0}, {"record_id": "HS-05", "sort_position": 6, "status": "ok", "adjusted_value": 30, "weight": 300.0}]}

## Second example (rounding)

Codebook: valid 1 to 12, missing 99, fill 6, South 48,200, West 15,750. Rows: Q7-311 South 99;
Q7-312 South 0; Q7-314 South 9; Q7-310 West 5; Q7-310 West 5.
South keeps 3 rows: 48200 / 3 = 16066.67. West keeps 1 row (second Q7-310 is a duplicate): 15750 / 1 = 15750.0.
Q7-312: 0 is below 1, so out_of_range, adjusted 1. Q7-311: missing, adjusted 6.

## Before answering

Check: same number of records as raw rows; every status is one of the four words; sort_position uses
each number 1..n exactly once; duplicates have adjusted_value 0 and weight 0.
