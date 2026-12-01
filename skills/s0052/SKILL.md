---
name: s0052
description: Summarize a clinical research budget (planned vs disbursed, remaining, percent used) as a single JSON object.
---

# Research Budget and Disbursement Summary (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, in this order:

{"budget_id": "<string>", "currency": "<string>", "total_planned": <number>, "total_disbursed": <number>, "remaining": <number>, "percent_used": <number>}

No markdown fences. No prose before or after.

## Steps

1. Read the budget_id and currency from the input.
2. Sum every planned amount into total_planned.
3. Sum every disbursement into total_disbursed.
4. remaining = total_planned - total_disbursed.
5. percent_used = total_disbursed / total_planned * 100, rounded to 2 decimal places. If total_planned is 0, percent_used is 0.
6. Numbers are JSON numbers, not strings.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not output numbers as strings.
- Do not add keys not listed above.
- Do not include disbursements marked "cancelled" in total_disbursed.

## Examples

### Example 1
Input:
budget_id: BUD-114
currency: USD
planned: 5000, 2500
disbursed: 1200, 800
status: ok, ok
Output:
{"budget_id": "BUD-114", "currency": "USD", "total_planned": 7500, "total_disbursed": 2000, "remaining": 5500, "percent_used": 26.67}
