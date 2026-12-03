---
name: s0215
description: Collect fees for licenses from a register; report total collected and each line's status.
---

# Collect fees for licenses (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: `total_collected` (number) and `lines` (array). Each line has `license_no`, `holder`, `fee_amount` (number), `payment_status` (one of collected, pending, waived). No markdown fences, no prose.

## Steps

1. Read every license line in the register, in order.
2. Copy `license_no` and `holder` exactly as written, keeping original capitalization and suffixes.
3. Convert `fee_amount` to a plain number: remove `$` and thousands separators (`2,200` becomes `2200`). Count digit groups: each comma stands for three more digits.
4. Set `payment_status`: `collected` when the line says collected, paid or received; `pending` when it says pending, due or outstanding; `waived` when it says waived or exempt.
5. `total_collected` is the sum of `fee_amount` for lines with status `collected` only. Waived and pending lines add nothing.
6. Keep every line in input order.

## Traps (Do Not Do These)

- Do not add pending or waived fees to the total.
- Do not drop digits when removing commas: `233,000` becomes `233000`.
- Do not change the case of holder names (`Harbor Supply Co` stays as is).
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
License lines: LIC-0101 Harbor Supply Co $1,250 paid; LIC-0102 Northfield Works $480 pending.
Output:
{"total_collected": 1250, "lines": [{"license_no": "LIC-0101", "holder": "Harbor Supply Co", "fee_amount": 1250, "payment_status": "collected"}, {"license_no": "LIC-0102", "holder": "Northfield Works", "fee_amount": 480, "payment_status": "pending"}]}

### Example 2
Input:
License lines: LIC-0103 Bramwell Goods $2,200 waived.
Output:
{"total_collected": 0, "lines": [{"license_no": "LIC-0103", "holder": "Bramwell Goods", "fee_amount": 2200, "payment_status": "waived"}]}
