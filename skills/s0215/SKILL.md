---
name: s0215
description: Compute license fees due and collected from a fee schedule and a list of license applications.
---

# Collect fees for licenses (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no extra prose:

{"currency": "<currency code>", "licenses": [{"license_id": "...", "fee_due": <number>, "collected": <number>, "status": "paid_in_full|partially_paid|unpaid"}], "total_collected": <number>}

## Steps

1. Copy the currency code exactly as stated.
2. For each license application, in input order, copy its license_id exactly (keep capitalization).
3. fee_due is the fee stated for that license. Copy it as a number.
4. collected is the amount actually paid. If none is paid, collected is 0.
5. status: "paid_in_full" when collected equals fee_due; "unpaid" when collected is 0; "partially_paid" otherwise.
6. total_collected is the sum of every collected value. Sum all of them, do not skip any.
7. Remove thousands separators when reading numbers: 233,000 becomes 233000. Keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a license from the list.
- Do not treat a partial payment as paid in full.
- Do not invent fields not in the output format.

## Examples

### Example 1
Input: Currency USD. License LIC-1001 for Harbor Supply Co, fee 250, paid 250. License LIC-1002 for Mill Street Deli, fee 400, paid 0.
Output:
{"currency": "USD", "licenses": [{"license_id": "LIC-1001", "fee_due": 250, "collected": 250, "status": "paid_in_full"}, {"license_id": "LIC-1002", "fee_due": 400, "collected": 0, "status": "unpaid"}], "total_collected": 250}

### Example 2
Input: Currency EUR. License LIC-2001 for Riverside Cafe, fee 1,200, paid 600.
Output:
{"currency": "EUR", "licenses": [{"license_id": "LIC-2001", "fee_due": 1200, "collected": 600, "status": "partially_paid"}], "total_collected": 600}
