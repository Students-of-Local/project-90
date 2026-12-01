---
name: s0274
description: Clean raw records by a valid range, weight the valid ones, and return a JSON summary with the weighted mean.
---

# Clean and Weight Raw Data (Project 90, <= 3B Tier)

Input: a valid range (min and max) and a list of raw records, each with an id, a value and a weight.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"records": [{"id": "<id>", "status": "kept", "weighted_value": 0.00}], "kept_count": 0, "total_weight": 0.00, "weighted_mean": 0.00}

- records: one entry per input record, SAME ORDER as the input, id copied exactly.
- status: "kept" or "dropped" (only these two words).
- kept_count: whole number (no decimals).
- All other numbers are plain JSON numbers (not in quotes), 2 decimals max.

## Steps

1. Write down valid min and valid max.
2. For each record, check the value: if min <= value <= max (the ends count as valid) -> "kept". Otherwise -> "dropped".
3. For each kept record: weighted_value = value * weight, rounded to 2 decimals.
   For each dropped record: weighted_value = 0.
4. kept_count = how many records are "kept".
5. total_weight = add up the WEIGHTS (not weighted values) of kept records.
6. weighted_mean = (add up all weighted_value of kept records) / total_weight, rounded to 2 decimals.
7. If nothing is kept: kept_count 0, total_weight 0, weighted_mean 0.
8. Re-read: same number of records as the input? Same order? Dropped ones have 0?

## Traps (Do Not Do These)

- Do not delete dropped records from the list; mark them "dropped".
- Do not drop a value that equals min or max.
- Do not divide by the number of records; divide by total_weight.
- Do not put weights of dropped records into total_weight.
- Do not wrap numbers in quotes. Do not add keys.

## Example

Input:
Valid range: 0 to 100.
Records: A1 value 40 weight 2; A2 value 120 weight 1; A3 value 60 weight 1.5; A4 value -5 weight 1.

Work: A1 ok, 40*2=80. A2 120>100 dropped. A3 ok, 60*1.5=90. A4 -5<0 dropped.
total_weight = 2+1.5 = 3.5. Sum = 80+90 = 170. Mean = 170/3.5 = 48.571... -> 48.57.

Output:
{"records": [{"id": "A1", "status": "kept", "weighted_value": 80.0}, {"id": "A2", "status": "dropped", "weighted_value": 0}, {"id": "A3", "status": "kept", "weighted_value": 90.0}, {"id": "A4", "status": "dropped", "weighted_value": 0}], "kept_count": 2, "total_weight": 3.5, "weighted_mean": 48.57}
