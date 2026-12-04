---
name: s0936
description: Complete and maintain time and attendance forms and inventory lists for a recreation program.
---

# Time and Attendance and Inventory Lists (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no fences, no prose:

{"worker": "<worker name exactly as given>", "total_hours": <number>, "overtime_hours": <number>, "items": [{"item": "<name>", "on_hand": <integer>, "status": "ok|low|missing"}]}

## Steps

1. Copy the worker name exactly, with its original capitalization.
2. Sum every shift hours value into total_hours.
3. overtime_hours = max(0, total_hours - overtime_threshold).
4. For each inventory line, copy the item name exactly and set on_hand to its count.
5. status: "missing" if count is 0; "low" if count is less than minimum; otherwise "ok".
6. Keep items in the order they appear in the input.

## Traps

- Do not wrap output in fences.
- Do not change item capitalization.
- Overtime is never negative.

## Examples

Input facts: worker Dana Pellerin, shifts 8, 9.5, 7, threshold 20, inventory Volleyballs count 4 minimum 6.
Output:
{"worker": "Dana Pellerin", "total_hours": 24.5, "overtime_hours": 4.5, "items": [{"item": "Volleyballs", "on_hand": 4, "status": "low"}]}
