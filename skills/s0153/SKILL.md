---
name: s0153
description: Develop or maintain cost estimates, forecasts, or cost models from a logistics cost packet.
---

# Logistics Cost Estimate and Forecast (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no prose:

{"project": "<project name copied exactly>", "base_total": <number>, "projected_total": <number>, "period_costs": [{"period": 1, "cost": <number>}, ...]}

## Steps

1. Copy the project name exactly, with its original capitalization. Example: `Harbor Supply Co lane 4`.
2. For each line item, compute quantity times unit cost. Sum them all to get base_total.
3. Read the escalation percent. Divide by 100 to get the rate. Example: 3% becomes 0.03.
4. For period p from 1 to the number of periods, cost_p = base_total times (1 + rate) to the power p. Round to 2 decimals.
5. projected_total is the sum of all period costs, rounded to 2 decimals.
6. Remove thousands separators when reading numbers: `233,000` becomes `233000`. Keep every digit.

## Traps (Do Not Do These)

- Do not change the capitalization of the project name.
- Do not drop digits when removing commas.
- Do not write the percent as a whole number in the formula; always divide by 100.
- Do not wrap output in markdown fences.

## Examples

### Example 1
Input: Project Harbor Supply Co lane 4. Items: Forklift lease 2 at 1500.0; Dock labor 10 at 45.5. Escalation 3%. Periods 2.
Base total: 2*1500 + 10*45.5 = 3000 + 455 = 3455.0.
Period 1: 3455 * 1.03 = 3558.65. Period 2: 3455 * 1.03^2 = 3665.41 (rounded).
projected_total = 3558.65 + 3665.41 = 7224.06.
Output: {"project": "Harbor Supply Co lane 4", "base_total": 3455.0, "projected_total": 7224.06, "period_costs": [{"period": 1, "cost": 3558.65}, {"period": 2, "cost": 3665.41}]}
