---
name: s0274
description: Clean a small list of survey records (check range and duplicates), then weight the valid ones and output a JSON summary with a weighted mean.
---

# Prepare data: check, exclude, weight (Project 90, <= 3B Tier)

The input lists a valid range (lower and upper limit) and several records. Each record has an id, a value and a weight.
You check each record for inaccuracies, then compute the weighted mean of the clean records.
Answer with ONE JSON object and nothing else.

## Output Format

No markdown fences, no prose before or after. Exactly these keys:

{"records": [{"id": "<id>", "status": "ok"}], "valid_count": 0, "excluded_count": 0, "total_weight": 0.00, "weighted_mean": 0.00}

- `records`: one entry per input record, in the SAME ORDER as the input, with the id copied exactly.
- `status` is one of: `ok`, `out_of_range`, `duplicate_id` (nothing else).
- `valid_count` and `excluded_count` are whole numbers.
- `total_weight` and `weighted_mean` are numbers rounded to 2 decimals.

## Steps

1. Find the lower limit and the upper limit of valid values. Both limits are valid (inclusive).
2. Go through the records in order. For each record decide the status:
   - If this id already appeared EARLIER in the list (even if that earlier record was bad): `duplicate_id`.
   - Else if value < lower limit or value > upper limit: `out_of_range`.
   - Else: `ok`.
   The first time an id appears it is never `duplicate_id`.
3. `valid_count` = number of `ok` records. `excluded_count` = number of all other records.
4. `total_weight` = sum of the weights of the `ok` records only.
5. `weighted_mean` = (sum of value x weight over the `ok` records) / total_weight. Round to 2 decimals (0.005 rounds up).
   If there are no `ok` records, use 0.00 for both `total_weight` and `weighted_mean`.
6. Write the JSON. Check: valid_count + excluded_count equals the number of input records.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not reorder, sort, or drop records. Excluded records still appear in `records`.
- Do not use excluded records in the totals.
- Do not use any status words other than the three above.
- A value equal to a limit is valid.
- Do not divide by the number of records; divide by the total weight.

## Example 1

Input:
Survey scores must be between 0 and 100 inclusive. Records:
A1: value 40, weight 2
A2: value 55, weight 1
A3: value 130, weight 1
A2: value 60, weight 3
A4: value 70, weight 1

Work:
- A1 ok. A2 ok (first time). A3 130 > 100 so out_of_range. A2 again so duplicate_id. A4 ok.
- valid_count 3, excluded_count 2.
- total_weight = 2 + 1 + 1 = 4.
- sum of value x weight = 80 + 55 + 70 = 205. 205 / 4 = 51.25.

Output:
{"records": [{"id": "A1", "status": "ok"}, {"id": "A2", "status": "ok"}, {"id": "A3", "status": "out_of_range"}, {"id": "A2", "status": "duplicate_id"}, {"id": "A4", "status": "ok"}], "valid_count": 3, "excluded_count": 2, "total_weight": 4.00, "weighted_mean": 51.25}

## Example 2

Input:
Keep readings from -5.0 to 5.0. Records:
R-1: value -5.0, weight 0.5
R-2: value 5.1, weight 2.0
R-3: value 1.5, weight 1.5

Work:
- R-1 equals the lower limit so ok. R-2 is above 5.0 so out_of_range. R-3 ok.
- total_weight = 0.5 + 1.5 = 2.0.
- sum = (-5.0 x 0.5) + (1.5 x 1.5) = -2.5 + 2.25 = -0.25. -0.25 / 2.0 = -0.125, rounds to -0.13.

Output:
{"records": [{"id": "R-1", "status": "ok"}, {"id": "R-2", "status": "out_of_range"}, {"id": "R-3", "status": "ok"}], "valid_count": 2, "excluded_count": 1, "total_weight": 2.00, "weighted_mean": -0.13}

Note: the checker may print `FIX:` lines. Fix exactly what they say and answer again with the full JSON.
