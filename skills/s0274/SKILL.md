---
name: s0274
description: Extract the valid range and the records from a survey text; a script then flags each record, counts, and computes the weighted mean.
---

# Survey records: extract the facts, the script does the rest

The input gives a valid range (lower and upper limit) and a list of records, each with an id, a value and a weight.
You do NOT decide statuses and you do NOT do any arithmetic. You only copy the facts into JSON.
A script (`render.py`) turns your JSON into the final answer.

## Output Format

Answer with ONE JSON object and nothing else (no prose, no explanation):

{"lower_limit": 0, "upper_limit": 100, "records": [{"id": "A1", "value": 40, "weight": 2}]}

- `lower_limit`, `upper_limit`: numbers from the range sentence (the smaller one first; keep the minus sign for negatives).
- `records`: EVERY record in the SAME ORDER as the input, including bad ones and repeated ids. Never drop, merge, sort or skip a record.
- `id`: copied exactly as a string. If an id appears twice, write it twice.
- `value` and `weight`: numbers copied exactly from the input (keep minus signs).
- Do not add any other keys (no status, no counts, no mean).

## Steps

1. Read the range sentence and write `lower_limit` and `upper_limit`.
2. Go through the records one by one, in order, and copy id, value, weight.
3. Check that the number of entries in `records` equals the number of records in the input.
4. Output the JSON only.

## Traps

- Do not judge whether a value is in range; just copy it, even if it is far outside.
- Do not skip a record because its id repeats or its value looks wrong.
- Do not mix up value and weight.
- Do not wrap the JSON in prose.

## Example

Input:
The valid range is -10 to 10. Records: ID: A1, value: 19.0, weight: 2.5, ID: B2, value: -6.0, weight: 4.5, ID: A1, value: -7.0, weight: 3.5

Output:
{"lower_limit": -10, "upper_limit": 10, "records": [{"id": "A1", "value": 19.0, "weight": 2.5}, {"id": "B2", "value": -6.0, "weight": 4.5}, {"id": "A1", "value": -7.0, "weight": 3.5}]}

The script then answers with statuses (A1 out_of_range, B2 ok, A1 duplicate_id), the counts, total weight and weighted mean.

If the script prints a `FIX:` line, correct your JSON as it says and answer again with the full JSON.
