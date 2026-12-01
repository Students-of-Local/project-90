---
name: s0274
description: Organize raw statistical records, flag inaccuracies, and apply adjustments and weights, returning one JSON object.
---

# Prepare Data for Processing (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"organized": [ {"id": <string>, "value": <number>, "weight": <number>, "adjusted": <number>} ], "inaccuracies": [ <string> ], "weighted_total": <number>}

## Steps

1. Read every record in the input. Each record has an id (string) and a raw value (number).
2. Organize: keep records in input order, one entry per id. Drop exact duplicate records (same id and same value), and note the duplicate in inaccuracies.
3. Check for inaccuracies: a value that is missing, not a number, negative, or outside the stated valid range is an inaccuracy. Write one sentence per problem, quoting the id.
4. Adjust: if the input gives an adjustment factor, adjusted = value * factor. Otherwise adjusted = value.
5. Weight: weight is the record's stated weight; if none is given, weight = 1.
6. weighted_total = sum over valid records of adjusted * weight, rounded to 2 decimal places.
7. Invalid records are excluded from organized values and from weighted_total, but remain listed in inaccuracies.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not put numbers in quotes; numbers are JSON numbers.
- Do not invent records or ids not present in the input.
- Do not round intermediate values; round only weighted_total.

## Examples

### Example 1
Input: records: A=10 (w=2), B=-4 (w=1). Factor 1.5.
Output:
{"organized": [{"id": "A", "value": 10, "weight": 2, "adjusted": 15}, {"id": "B", "value": -4, "weight": 1, "adjusted": -6}], "inaccuracies": ["B: negative value"], "weighted_total": 30}

Note: B is listed in organized but excluded from weighted_total, so weighted_total = 15 * 2 = 30.
