---
name: s1149
description: Prepare a bank deposit from a cage fund ledger, balancing each drawer's counted cash against its assigned fund.
---

# Cage fund ledger: extract drawers

A script does the subtraction and the total. You only copy the facts and label each drawer.

## Output Format

Return one JSON object only. No markdown fences, no prose, no other fields.

{"drawers": [{"drawer": "<name>", "assigned": <number>, "counted": <number>, "status": "balanced" | "over" | "short"}]}

Do NOT write deposit or deposit_total. The script computes them.

## Steps

1. Find every drawer line in the ledger (formats like `Drawer 3: assigned fund 5,000, counted cash 5,120.` or `Drawer 3 | assigned fund 5000 | cash counted 5120`).
2. `drawer`: copy the name character for character, with its original capitalization (`Drawer 3`). Keep the ledger order, even when the numbers are not in sequence.
3. `assigned`: the assigned fund as a plain number. Remove `$` and commas but keep every digit: `$7,000` becomes `7000`, `233,000` becomes `233000` (each comma stands for three more digits).
4. `counted`: the counted cash, same rules. Do not mix up the two numbers: assigned fund is the fixed fund, counted cash is the cash actually found.
5. `status`: work out counted minus assigned for each drawer, then look at the sign:
   - `balanced`: the difference is exactly 0 (counted equals assigned).
   - `over`: the difference is positive (counted is the BIGGER number).
   - `short`: the difference is negative (counted is the SMALLER number).
   Check each one: 8860 counted vs 9000 assigned is smaller, so `short`. Judge every drawer on its own numbers; do not copy the status of the previous drawer.
6. Every drawer gets its own object, one per ledger line, nothing skipped, nothing added.

## Traps

- Do not wrap the output in ``` fences.
- Do not change a drawer name's capitalization or spacing.
- Do not add deposit or deposit_total; the script computes them.
- Do not copy a number from one drawer into another.
- If the script prints a FIX line, change only what it says.

## Example

Input:
Drawer 3: assigned fund $5,000, counted cash $5,120.
Drawer 7: assigned fund $3,000, counted cash $2,980.
Drawer 9: assigned fund $4,000, counted cash $4,000.

Output:
{"drawers": [{"drawer": "Drawer 3", "assigned": 5000, "counted": 5120, "status": "over"}, {"drawer": "Drawer 7", "assigned": 3000, "counted": 2980, "status": "short"}, {"drawer": "Drawer 9", "assigned": 4000, "counted": 4000, "status": "balanced"}]}

Second example (pipe format, capitalized multi-word name kept as written):

Input:
Harbor Supply Co | assigned fund 9000 | cash counted 8860

Output:
{"drawers": [{"drawer": "Harbor Supply Co", "assigned": 9000, "counted": 8860, "status": "short"}]}
