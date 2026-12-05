---
name: s1014
description: Report every open position and its trading result (realized and unrealized P&L) from a blotter.
---

# Report all positions or trading results (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"positions": [{"instrument": "...", "side": "long" or "short", "quantity": <integer>, "realized_pnl": <number>, "unrealized_pnl": <number>}]}

## Steps

1. Find every position line in the blotter. Include every open position, one object per line. Do not skip any.
2. Copy the instrument name exactly, with its original capitalization and spelling.
3. Set side to "long" if the line says long, bought or buy. Set it to "short" if the line says short, sold or sell.
4. Quantity is the open units held as a whole number. Remove thousands separators and keep every digit: 1,250 becomes 1250.
5. realized_pnl is the realized profit or loss, a signed number. A loss is negative. If none is stated, use 0.
6. unrealized_pnl is the unrealized profit or loss, a signed number. A loss is negative. If none is stated, use 0.
7. Keep the blotter's order of positions.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a position because its P&L is zero.
- Do not change the capitalization of an instrument name.
- Do not drop digits when removing commas: 233,000 is 233000.
- Do not treat a loss as positive. Write the minus sign.
- Do not add fields that are not in the output shape.

## Examples

### Example 1
Input:
Harbor Supply Co, bought 1,200 units, realized 500.00, unrealized -75.50.
Output:
{"positions": [{"instrument": "Harbor Supply Co", "side": "long", "quantity": 1200, "realized_pnl": 500.0, "unrealized_pnl": -75.5}]}

### Example 2
Input:
QTX Index Fund, sold 45 units, realized 0, unrealized 87.25.
Output:
{"positions": [{"instrument": "QTX Index Fund", "side": "short", "quantity": 45, "realized_pnl": 0.0, "unrealized_pnl": 87.25}]}
