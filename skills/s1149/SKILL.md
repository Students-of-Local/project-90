---
name: s1149
description: Prepare a bank deposit from a cage fund ledger, balancing each drawer's counted cash against its assigned fund.
---

# Prepare Bank Deposits, Balancing Assigned Funds (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

{"deposit_total": <number>, "drawers": [{"drawer": <string>, "assigned": <number>, "counted": <number>, "deposit": <number>, "status": "balanced" | "over" | "short"}]}

## Steps

1. Read every drawer line in the ledger. Copy each drawer name exactly, with its original capitalization (for example `Drawer 3`).
2. For each drawer, read the assigned fund and the counted cash in dollars.
3. deposit = counted - assigned. Keep two decimals.
4. status: "balanced" if counted equals assigned; "over" if counted is greater; "short" if counted is less.
5. deposit_total = sum of all drawer deposits, two decimals.
6. Keep the drawers in the order they appear in the ledger.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change a drawer name's capitalization or spacing.
- Do not drop a drawer because its deposit is zero; list it as "balanced".
- When a number has thousands separators, keep every digit: `5,120` is `5120`.

## Examples

### Example 1
Input:
Drawer 3: assigned 5,000, counted 5,120.
Drawer 7: assigned 3,000, counted 2,980.
Output:
{"deposit_total": 100.0, "drawers": [{"drawer": "Drawer 3", "assigned": 5000, "counted": 5120, "deposit": 120.0, "status": "over"}, {"drawer": "Drawer 7", "assigned": 3000, "counted": 2980, "deposit": -20.0, "status": "short"}]}
