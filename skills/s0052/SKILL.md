---
name: s0052
description: Summarize budget variance for one clinical research budget line item as a JSON object.
---

# Clinical Research Budget Variance (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with these keys, in this order:

{"line_item": "...", "category": "...", "currency": "...", "planned": 0, "actual": 0, "variance": 0, "variance_percent": 0, "status": "..."}

No markdown fences. No prose.

## Steps

1. Copy the line item name exactly.
2. Pick category from: personnel, supplies, travel, subject_payments, overhead.
3. Pick currency from: USD, EUR, GBP.
4. planned = planned amount as a number. actual = actual disbursed amount as a number.
5. variance = actual minus planned (keep sign).
6. variance_percent = variance divided by planned times 100, rounded to 2 decimals.
7. status: "over_budget" if actual > planned, "under_budget" if actual < planned, else "on_budget".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not compute variance as planned minus actual.
- Do not add keys that are not listed.
- Do not write numbers as strings.

## Examples

### Example 1
Input: Line "Travel Reimbursement" (travel, USD). Planned 1000, actual 1150.
Output:
{"line_item": "Travel Reimbursement", "category": "travel", "currency": "USD", "planned": 1000, "actual": 1150, "variance": 150, "variance_percent": 15.0, "status": "over_budget"}
