---
name: s0052
description: Reconcile planned versus actual disbursements for each clinical study budget line and report status and remaining balance.
---

# Research Budget Reconciliation (Project 90, <= 3B Tier)

## Output Format

Reply with one JSON object only, no markdown fences, no prose:

{"study": "<study name>", "lines": [{"line": "<line>", "planned": <int>, "disbursed": <int>, "remaining": <int>, "status": "under|on_plan|over"}]}

## Steps

1. Copy the study name exactly, with its original capitalization.
2. For each budget line, copy the line label exactly with its original capitalization.
3. Remove thousands separators but keep every digit: `233,000` becomes `233000`.
4. planned = the appropriation amount for the line.
5. disbursed = the sum of all register rows for that line.
6. remaining = planned minus disbursed (can be negative).
7. status: `under` when disbursed is less than planned; `on_plan` only when disbursed equals planned exactly; `over` when disbursed is greater than planned. Note that `on_plan` means exact equality, not "close to".
8. Keep the lines in the order they appear in the appropriation.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not call a line `on_plan` unless the two figures are identical.
- Do not drop digits when removing commas.
- Do not change the capitalization of names, such as writing `Harbor Cardiac Trial` as `harbor cardiac trial`.

## Examples

### Example 1
Input:
Appropriation: Harbor Cardiac Trial
- Site Staff Salaries: 120,000
- Patient Travel: 9,000
Registers: Site Staff Salaries 118,500 paid; Patient Travel 9,800 paid.

Output:
{"study": "Harbor Cardiac Trial", "lines": [{"line": "Site Staff Salaries", "planned": 120000, "disbursed": 118500, "remaining": 1500, "status": "under"}, {"line": "Patient Travel", "planned": 9000, "disbursed": 9800, "remaining": -800, "status": "over"}]}
