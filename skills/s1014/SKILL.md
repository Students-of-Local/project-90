---
name: s1014
description: Report every open position and its trading result (unrealized plus realized gain or loss) from a brokerage statement.
---

# Report Positions and Trading Results (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `account_id` and `positions`. `positions` is an array with one object per position, in statement order. Each object has `symbol`, `quantity`, `unrealized_gain`, `realized_gain`, `total_result`. No markdown fences, no prose.

## Steps

1. Copy the account identifier exactly, with its original capitalization.
2. For each position line, copy the symbol exactly, with its original capitalization.
3. quantity is the integer units held. Negative means short.
4. unrealized_gain = quantity_market_value - cost_basis, where market value = market_price * abs(quantity) with the sign of quantity applied. Keep the sign.
5. realized_gain is copied from the statement.
6. total_result = unrealized_gain + realized_gain.
7. Write numbers without thousands separators. Keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a position, even one with zero result.
- Do not change the sign of a loss.
- Do not write "1,234"; write 1234.

## Examples

### Example 1
Input: Account ACCT-4471. Position HRBR qty 120 cost 4800.0 price 45.5 realized 310.0.
Output:
{"account_id": "ACCT-4471", "positions": [{"symbol": "HRBR", "quantity": 120, "unrealized_gain": 660.0, "realized_gain": 310.0, "total_result": 970.0}]}

### Example 2
Input: Account Harbor Supply Co. Position MTLX qty -50 cost 2250.0 price 41.0 realized -95.0.
Output:
{"account_id": "Harbor Supply Co", "positions": [{"symbol": "MTLX", "quantity": -50, "unrealized_gain": 300.0, "realized_gain": -95.0, "total_result": 205.0}]}
