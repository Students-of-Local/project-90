---
name: s0274
description: Clean a raw survey data file with its codebook (flag duplicate, missing, out-of-range records, fix units) and weight the kept records by stratum, answering as one JSON object.
---

# Survey Data Cleaning and Weighting (Project 90, <= 3B Tier)

Input: a raw data file (record ID, stratum, value, unit), a codebook (valid range, missing code), and a stratum population table.
Output: ONE JSON object. No ``` fences, no text before or after.

## Output Format

{"records": [{"record_id": "R-101", "stratum": "Harbor District", "status": "keep", "adjusted_value": 3200}],
 "strata": [{"stratum": "Harbor District", "kept_n": 2, "weight": 600.0, "weighted_total": 4320000}],
 "kept_total": 3,
 "weighted_grand_total": 6560000}

- `records`: one entry for EVERY file row, in file order (repeated IDs too).
- `strata`: one entry for every row of the population table, in table order.
- Copy IDs and stratum names character for character, same capitalization.
- Numbers: digits only. `52,000` becomes `52000` (keep every digit; each comma is three more digits).

## Steps

1. Read the codebook: valid_min, valid_max, missing_code.
2. Go through the file rows top to bottom. For each row decide `status` with the FIRST rule that fits:
   1. `duplicate`: this record ID already appeared in an earlier row (any earlier row, whatever its status). The first row with that ID is not a duplicate.
   2. `missing`: the raw value equals the missing code (check the raw value, before any unit change).
   3. `out_of_range`: adjusted value is below valid_min or above valid_max (equal to a limit is still fine, so it is NOT out_of_range).
   4. `keep`: none of the above.
3. Adjust the unit: unit `dollars` means adjusted = raw. Unit `thousands` means adjusted = raw x 1000 (4 becomes 4000).
4. `adjusted_value` = the adjusted value if status is `keep`, otherwise 0.
5. For each stratum in the population table:
   - `kept_n` = number of records with status `keep` in that stratum.
   - `weight` = population / kept_n, rounded to 2 decimals. If kept_n is 0, weight is 0 and weighted_total is 0.
   - `weighted_total` = population x (sum of adjusted_value of kept records in the stratum) / kept_n, rounded half up to a whole number.
6. `kept_total` = number of records with status `keep`.
7. `weighted_grand_total` = sum of all `weighted_total` values.
8. Before answering: records count equals file rows; duplicates only on repeated IDs; non-keep records have adjusted_value 0.

## Traps (Do Not Do These)

- Do not drop bad rows: they stay in `records` with their status.
- Do not reorder rows or strata.
- A duplicate is the later row, never the first. A duplicate is `duplicate` even if its value is also missing or out of range.
- Do not apply the x1000 before the missing-code test.
- Do not keep a value only because it looks plausible: test it against valid_min and valid_max after adjusting.
- Do not add keys, comments or fences.

## Example

Input:
Codebook: monthly income, valid 500 to 20,000 dollars; missing code -9; unit column says dollars or thousands.
Population table: Harbor District 1,200; Upland 800.
File:
R-101, Harbor District, 3200, dollars
R-102, Harbor District, 4, thousands
R-103, Upland, -9, dollars
R-101, Upland, 2500, dollars
R-104, Upland, 90, thousands
R-105, Upland, 2800, dollars
R-106, Harbor District, 300, dollars

Work:
- R-101 first time, 3200 in range: keep 3200.
- R-102: 4 thousands = 4000, in range: keep 4000.
- R-103: -9 is the missing code: missing, 0.
- R-101 again: ID seen before: duplicate, 0.
- R-104: 90 x 1000 = 90000 > 20000: out_of_range, 0.
- R-105: keep 2800.
- R-106: 300 < 500: out_of_range, 0.
- Harbor District: kept_n 2, sum 7200, weight 1200/2 = 600.00, total 1200 x 7200 / 2 = 4320000.
- Upland: kept_n 1, sum 2800, weight 800.00, total 800 x 2800 / 1 = 2240000.
- kept_total 3; grand total 4320000 + 2240000 = 6560000.

Output:
{"records": [{"record_id": "R-101", "stratum": "Harbor District", "status": "keep", "adjusted_value": 3200}, {"record_id": "R-102", "stratum": "Harbor District", "status": "keep", "adjusted_value": 4000}, {"record_id": "R-103", "stratum": "Upland", "status": "missing", "adjusted_value": 0}, {"record_id": "R-101", "stratum": "Upland", "status": "duplicate", "adjusted_value": 0}, {"record_id": "R-104", "stratum": "Upland", "status": "out_of_range", "adjusted_value": 0}, {"record_id": "R-105", "stratum": "Upland", "status": "keep", "adjusted_value": 2800}, {"record_id": "R-106", "stratum": "Harbor District", "status": "out_of_range", "adjusted_value": 0}], "strata": [{"stratum": "Harbor District", "kept_n": 2, "weight": 600.0, "weighted_total": 4320000}, {"stratum": "Upland", "kept_n": 1, "weight": 800.0, "weighted_total": 2240000}], "kept_total": 3, "weighted_grand_total": 6560000}
