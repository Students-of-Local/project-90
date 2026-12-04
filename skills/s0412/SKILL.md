---
name: s0412
description: Produce a maintenance schedule summary (unit, interval, next due day, status) for electronics equipment from a service record.
---

# Maintenance Schedule Summary (Project 90, <= 3B Tier)

## Output Format

Reply with one JSON object only, no markdown fences, no extra prose:

{"unit_name": "<unit name exactly as written>", "interval_days": <integer>, "next_due_day": <integer>, "status": "<current|due_soon|overdue>"}

## Steps

1. Find the unit name. Copy it character for character with its original capitalization.
2. Find the service interval in days. Write it as a whole integer.
3. Find the last service day and the due day. Use the due day as the next due day.
4. Choose status by these exact rules: `overdue` if the due day is before the current day; `due_soon` if the due day is within 7 days after the current day; otherwise `current`.
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the unit name (e.g. keep `Bench Analyzer 4`).
- Do not put a number in quotes.
- `current` is the default; do not use it when the due day is within 7 days.

## Examples

### Example 1
Input:
Unit: Bench Analyzer 4. Service every 90 days. Last serviced day 10. Next due day 100. Current day 20.
Output:
{"unit_name": "Bench Analyzer 4", "interval_days": 90, "next_due_day": 100, "status": "current"}

### Example 2
Input:
Unit: Harbor Scope 2. Interval 30 days. Last service day 60. Next due day 90. Current day 88.
Output:
{"unit_name": "Harbor Scope 2", "interval_days": 30, "next_due_day": 90, "status": "due_soon"}
