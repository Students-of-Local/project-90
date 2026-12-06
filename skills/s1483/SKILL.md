---
name: s1483
description: Calculate aircraft compartment load weights from a chart and cargo lines with zero failures.
---

# Aircraft Compartment Load Weight (Project 90, <= 3B Tier)

## Output Format
Return only one JSON object. No markdown fences. Skeleton:
{"aircraft_registration":"...","compartments":[{"compartment_code":"...","total_load_lb":0.0,"max_load_lb":0.0,"status":"within_limit"}]}

## Steps
1. Read the current input only. Take every value from it. If a value is absent, use 0 or an empty list.
2. Copy `aircraft_registration` character for character.
3. For each chart row in the same order, copy `compartment_code` character for character and `max_load_lb` as a number.
4. For each chart row, add `quantity * unit_weight_lb` for every cargo line whose `compartment_code` exactly matches the chart row. Ignore lines with no matching chart row.
5. Round the sum to one decimal place. Remove thousands separators by keeping every digit: `233,000` becomes `233000`.
6. Set status by exact rule: `within_limit` only when total < max; `at_limit` only when total == max; `over_limit` only when total > max.
7. Output every chart row in input order. Do not add, drop, or reorder rows.

## Traps
- Do not copy any name, ID, or number from the example.
- Do not wrap output in fences.
- Do not use everyday meanings; `at_limit` means exact equality only.

## Examples
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)
Input: aircraft registration N7421X; chart Forward Cabin One max 1200; Aft Hold Two max 950; cargo L-101 Forward Cabin One 12 x 45.5; L-102 Forward Cabin One 8 x 30; L-103 Aft Hold Two 20 x 47.5.
Output: {"aircraft_registration":"N7421X","compartments":[{"compartment_code":"Forward Cabin One","total_load_lb":786.0,"max_load_lb":1200,"status":"within_limit"},{"compartment_code":"Aft Hold Two","total_load_lb":950.0,"max_load_lb":950,"status":"at_limit"}]}