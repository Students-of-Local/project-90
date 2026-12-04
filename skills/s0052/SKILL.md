---
name: s0052
description: Reconcile a study's planned budget lines against its disbursement register and report totals, variances and per-line status.
---

# Research Budget Reconciliation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"study": <string>, "currency": <string>, "appropriation": <number>, "total_planned": <number>, "total_disbursed": <number>, "remaining": <number>, "lines": [{"category": <string>, "planned": <number>, "disbursed": <number>, "variance": <number>, "status": <string>}]}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy the study identifier and currency exactly as written in the input.
2. Read the total approved budget (appropriation). Remove thousands separators but keep every digit.
3. For each budget line in the schedule, in order, copy its category name exactly, then read its planned amount.
4. For each line, add every disbursement register entry posted to that category to get `disbursed`. Entries marked pending still count as disbursed only if the register lists them as disbursed.
5. `variance` = planned minus disbursed.
6. `status`: `under` when disbursed is less than planned, `on_budget` when disbursed equals planned, `over` when disbursed is greater than planned. This is the exact rule; `on_budget` holds only on exact equality.
7. `total_planned` = sum of all planned amounts. `total_disbursed` = sum of all disbursed amounts. `remaining` = appropriation minus total_disbursed.
8. Check that every budget line appears in `lines`, in schedule order.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a digit when removing commas: `233,000` becomes `233000`.
- Do not copy category names with changed capitalization (`Site Staff Salaries` stays as written).
- Do not call a line `on_budget` unless disbursed equals planned exactly.
- Do not invent lines that are not in the schedule.

## Examples

### Example 1
Input: Study HV-204 (USD). Appropriation 250,000. Schedule: Site Staff Salaries planned 120,000; Patient Travel planned 8,000. Register: Site Staff Salaries 96,500 approved; Patient Travel 8,450 pending.
Output:
{"study": "Study HV-204", "currency": "USD", "appropriation": 250000, "total_planned": 128000, "total_disbursed": 104950, "remaining": 145050, "lines": [{"category": "Site Staff Salaries", "planned": 120000, "disbursed": 96500, "variance": 23500, "status": "under"}, {"category": "Patient Travel", "planned": 8000, "disbursed": 8450, "variance": -450, "status": "over"}]}
