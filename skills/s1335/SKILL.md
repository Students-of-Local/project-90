---
name: s1335
description: Record work orders and test/maintenance reports for audiovisual equipment installation and repair, producing a structured record entry.
---

# Keep Records of Work Orders and Test and Maintenance Reports (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

## Steps

1. Read the work order and report text.
2. Copy string facts exactly, including original capitalization.
3. Remove thousands separators from numbers, keeping every digit (`233,000` becomes `233000`).
4. Fill each field from the matching fact. Do not add fields.
5. Dates use `YYYY-MM-DD`.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not drop digits when removing commas.
- Do not change the capitalization of names such as `Harbor Supply Co`.

## Examples

### Example 1
Input facts: work order WO-2291 for Harbor Supply Co, test passed, maintenance interval 90 days.
Output:
{"work_order_id": "WO-2291", "client": "Harbor Supply Co", "report_type": "test", "result": "pass", "interval_days": 90}
