---
name: s0412
description: Build a maintenance schedule report entry per equipment unit (next due date and status) from a maintenance log.
---

# Maintenance Schedule and Documentation Report (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object. No markdown fences, no prose.

{"site": "<site name copied exactly>", "report_date": "YYYY-MM-DD", "entries": [{"unit_id": "<unit id copied exactly>", "next_due": "YYYY-MM-DD", "status": "due|overdue|scheduled"}]}

## Steps

1. Copy the site name exactly, including capitalization and any suffix word.
2. Copy the report date (the `today` value) as written.
3. For each unit, in input order:
   a. Copy unit_id exactly.
   b. Compute next_due = last_service + interval_days (add the days to the calendar date).
   c. Compare next_due with today:
      - next_due earlier than today: status = overdue
      - next_due equal to today: status = due
      - next_due later than today: status = scheduled
4. Output one entry per unit. Do not drop or reorder units.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the case of site or unit names.
- The status `due` holds only when next_due equals today exactly; it does not mean "soon".
- Do not write numbers with thousands separators.

## Examples

### Example 1
Input: Site Ferrin Site, today 2026-03-01. Unit PSU-0417, interval 90, last service 2026-01-10.
Next due: 2026-01-10 + 90 days = 2026-04-10, later than today, so status scheduled.
Output:
{"site": "Ferrin Site", "report_date": "2026-03-01", "entries": [{"unit_id": "PSU-0417", "next_due": "2026-04-10", "status": "scheduled"}]}

### Example 2
Input: unit CHG-0023, interval 180, last service 2025-12-02, today 2026-03-01.
Next due: 2025-12-02 + 180 days = 2026-05-31, later than today, status scheduled.
Output entry: {"unit_id": "CHG-0023", "next_due": "2026-05-31", "status": "scheduled"}
