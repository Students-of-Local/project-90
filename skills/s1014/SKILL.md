---
name: s1014
description: Report every open position and its trading result from a ledger excerpt.
---

# Report Positions and Trading Results (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else:

{"positions": [{"instrument": "<name>", "side": "long" or "short", "quantity": <integer>, "realized_result": <number>}]}

No markdown fences. No prose.

## Steps

1. Read every line of the ledger excerpt that names a position or a trade.
2. For each instrument, copy its name exactly, with the original capitalization (for example `Harbor Supply Co`).
3. Side: a held long position is `long`; a short position is `short`. The words `bought` or `buy` mean long; `sold` or `sell` mean short.
4. Quantity: copy the units held at close as an integer. Remove thousands separators but keep every digit (`233,000` becomes `233000`).
5. Realized result: copy the realized profit (positive) or loss (negative) in dollars as a number. Keep the sign.
6. Report every instrument that has an open position. Do not drop any.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change instrument capitalization.
- Do not drop a comma digit group.
- Do not invent positions not in the input.

## Examples

### Example 1
Input:
Harbor Supply Co: bought 120 units, realized profit 340.5 dollars.
Output:
{"positions": [{"instrument": "Harbor Supply Co", "side": "long", "quantity": 120, "realized_result": 340.5}]}

### Example 2
Input:
Quillon Metals: sold 233,000 units, realized loss 1200 dollars.
Output:
{"positions": [{"instrument": "Quillon Metals", "side": "short", "quantity": 233000, "realized_result": -1200}]}
