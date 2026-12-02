---
name: s1312
description: Build a maintenance, repair and required-update record for one medical device from a service log.
---

# Medical Equipment Maintenance Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no fences, no prose:

{"asset_id": "<asset tag>", "model": "<model>", "records": [{"date": "YYYY-MM-DD", "kind": "preventive|corrective|required_update", "description": "<text>", "parts_cost": <number>}], "total_parts_cost": <number>}

## Steps

1. Copy asset_id and model character for character, keeping original capitalization.
2. List every event in input order. Do not drop or merge events.
3. For each event, set kind by these rules: preventive = routine PM or scheduled maintenance; corrective = a repair or fault fix; required_update = a firmware, safety or recall update.
4. Copy the description text exactly as written.
5. Write the date as YYYY-MM-DD.
6. parts_cost is the number as written; remove dollar signs and thousands commas, keeping every digit (233,000 becomes 233000).
7. total_parts_cost is the sum of all parts_cost values.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not rename kinds; use only the three enum values.
- Do not drop events that have zero cost.
- Do not change capitalization of names such as `Vitalix 300 Monitor`.

## Examples

### Example 1
Input: device Vitalix 300 Monitor, asset BME-4471. Event 2025-03-22 corrective "Replaced SpO2 sensor cable" $84.50.
Output: {"asset_id": "BME-4471", "model": "Vitalix 300 Monitor", "records": [{"date": "2025-03-22", "kind": "corrective", "description": "Replaced SpO2 sensor cable", "parts_cost": 84.5}], "total_parts_cost": 84.5}
