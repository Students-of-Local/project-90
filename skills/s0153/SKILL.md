---
name: s0153
description: Compute a logistics cost estimate, forecast, or model total and per-load cost from a worksheet.
---

# Logistics Cost Estimate / Forecast / Model (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"lane": "<lane name exactly as written>", "total_cost": <number>, "cost_per_load": <number>}

## Steps

1. Copy the lane name character for character, keeping its original capitalization.
2. For each lane leg, multiply rate_per_mile by miles, then by loads. Add the results.
3. Add the fixed overhead once to that sum. This gives total_cost.
4. Total the loads across all legs. cost_per_load = total_cost divided by total loads, rounded to 2 decimals.
5. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add overhead to each leg; add it once.
- Do not drop digits when removing thousands separators: 233,000 is 233000.

## Examples

### Example 1
Input: Lane "Harbor Supply Co", one leg 2.5 per mile, 400 miles, 3 loads, overhead 1200.
Output: {"lane": "Harbor Supply Co", "total_cost": 4200.0, "cost_per_load": 1400.0}
