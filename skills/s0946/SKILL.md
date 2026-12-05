---
name: s0946
description: Keep records documenting animal health, diet, or behavior from a dated observation log.
---

# Animal Record Keeping (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"animal": "<animal name exactly as given>", "records": [{"date": "YYYY-MM-DD", "category": "health|diet|behavior", "note": "<note exactly as given>", "value": <number>}]}

## Steps

1. Copy the animal name exactly, with its original capitalization and any number suffix (`Juniper 7` stays `Juniper 7`).
2. Go through the observations in input order. Make one record per observation.
3. For each record, copy the date as written.
4. Set category by the exact rule: `health` if the entry mentions health, vet, temp, or weight; `diet` if it mentions diet, feed, meal, or ate; `behavior` if it mentions behavior, mood, reacted, or calm.
5. Copy the note exactly as written.
6. Set value to the numeric reading the entry states (for example 38.6 from "temp 38.6"). If the entry states no number, use 0.
7. Output only the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not rename the animal or change its capitalization.
- Do not reorder records.
- Do not drop an observation, even one with no number.
- Do not write a value as a string.

## Examples

### Example 1
Input: animal Juniper 7; entries: 2026-01-03 "vet check, temp 38.6"; 2026-01-04 "ate full meal".
Output:
{"animal": "Juniper 7", "records": [{"date": "2026-01-03", "category": "health", "note": "vet check, temp 38.6", "value": 38.6}, {"date": "2026-01-04", "category": "diet", "note": "ate full meal", "value": 0}]}
