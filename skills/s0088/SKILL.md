---
name: s0088
description: Check cash flow and reserve levels against regulatory minimums and report compliance status.
---

# Cash Flow and Reserve Compliance Check (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"entity": "<entity name>", "period_end": "<YYYY-MM-DD>", "net_cash_flow": <number>, "reserve_ratio_pct": <number>, "reserve_status": "meets_requirement" or "below_requirement", "regulation": "<regulation id>"}

## Steps

1. Copy entity name character for character with original capitalization (example: `Harbor Supply Co`).
2. Copy the period end date as YYYY-MM-DD.
3. Net cash flow = operating cash inflow minus operating cash outflow. Keep every digit when reading numbers: `233,000` becomes `233000`.
4. Reserve ratio percent = reserve balance divided by required reserve, times 100. Round to 2 decimals.
5. reserve_status is `meets_requirement` only when reserve balance is greater than or equal to required reserve. Otherwise `below_requirement`. Note: "meets" here means greater-or-equal; do not use the everyday sense of "nearly enough".
6. Copy the regulation identifier exactly as cited.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop digits when removing commas.
- Do not change capitalization of the entity name.
- Do not compute net cash flow as outflow minus inflow.

## Examples

### Example 1
Input facts: entity Harbor Supply Co, period end 2026-03-31, inflow 480000, outflow 412000, reserve balance 233000, required reserve 200000, regulation Reg 12-B.
Output:
{"entity": "Harbor Supply Co", "period_end": "2026-03-31", "net_cash_flow": 68000, "reserve_ratio_pct": 116.5, "reserve_status": "meets_requirement", "regulation": "Reg 12-B"}
