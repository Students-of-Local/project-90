---
name: s1338
description: Record each small-engine repair from a shop work-order log as work order, equipment, repair, labor hours, and parts with quantities.
---

# Small-Engine Repair Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"records": [{"work_order": "...", "equipment": "...", "repair": "...", "labor_hours": 1.5, "parts": [{"part_number": "...", "quantity": 1}]}]}

## Steps

1. Find every work order in the log. Make one record per work order, in the order they appear.
2. Copy `work_order`, `equipment` and `repair` exactly as written, with original capitalization. Do not drop prefixes such as `WO-`.
3. Labor is stated in minutes. Convert to hours: divide by 60. Keep the decimal (90 minutes -> 1.5, 45 minutes -> 0.75). Do not round to whole hours.
4. Parts: copy each `part_number` exactly. Copy `quantity` as an integer. A work order with no parts gets `"parts": []`.
5. Do not add, merge, or skip work orders. Do not invent parts.

## Traps

- Do not wrap output in ``` fences.
- Do not turn minutes into whole hours by rounding.
- Do not change the case or punctuation of part numbers and equipment names.
- A line like `Labor: 1 h 15 min` means 75 minutes -> 1.25 hours.

## Examples

### Example 1
Input:
WO-4417 | Ridgeline 21in Mower | Replaced carburetor and fuel line | Labor 90 min | Parts: CB-7733 x1, FL-2201 x2
Output:
{"records": [{"work_order": "WO-4417", "equipment": "Ridgeline 21in Mower", "repair": "Replaced carburetor and fuel line", "labor_hours": 1.5, "parts": [{"part_number": "CB-7733", "quantity": 1}, {"part_number": "FL-2201", "quantity": 2}]}]}

### Example 2
Input:
WO-4420 | Harbor Pump Unit | Cleaned spark arrestor | Labor 45 min | no parts
Output:
{"records": [{"work_order": "WO-4420", "equipment": "Harbor Pump Unit", "repair": "Cleaned spark arrestor", "labor_hours": 0.75, "parts": []}]}
