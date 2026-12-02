---
name: s0071
description: Estimate total repair and preventive maintenance cost for a wind energy operations period from a maintenance log.
---

# Wind Energy Operations Cost Estimate (s0071)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"period": "<period label>", "preventive_maintenance_cost": <number>, "repair_cost": <number>, "total_cost": <number>, "currency": "USD"}

## Steps

1. Copy the period label exactly as written in the log header, with original capitalization.
2. For each preventive maintenance line, compute hours x hourly rate + parts cost. Add them all: this is preventive_maintenance_cost.
3. For each repair line, compute hours x hourly rate + parts cost. Add them all: this is repair_cost.
4. total_cost = preventive_maintenance_cost + repair_cost.
5. Write numbers as plain decimals. Remove thousands separators but keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add a currency symbol to numbers; currency is always "USD".
- Do not drop digits when removing commas: 233,000 becomes 233000.
- Do not include parts-only lines without labor in the labor calculation; parts are always added.

## Examples

### Example 1
Input: Period: Q2 2026. PM: 4 hours at 85 per hour, parts 120. Repair: 6 hours at 95 per hour, parts 1400.
Output: {"period": "Q2 2026", "preventive_maintenance_cost": 460, "repair_cost": 1970, "total_cost": 2430, "currency": "USD"}

### Example 2
Input: Period: Harbor Supply Co Annual. PM: 12 hours at 110 per hour, parts 2,300. Repair: 20 hours at 130 per hour, parts 15,000.
Output: {"period": "Harbor Supply Co Annual", "preventive_maintenance_cost": 3620, "repair_cost": 17600, "total_cost": 21220, "currency": "USD"}
