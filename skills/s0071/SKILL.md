---
name: s0071
description: Estimate operations costs (repairs and preventive maintenance) for a wind energy site and return a JSON total and breakdown.
---

# Wind Energy Operations Cost Estimate (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object, no markdown fences, no prose:

{"site": "<site name>", "total_cost": <number>, "breakdown": [{"category": "repair", "cost": <number>}, {"category": "preventive_maintenance", "cost": <number>}]}

## Steps

1. Read the input. Find the site name.
2. List every cost line item. Assign each to exactly one category:
   - "repair" if the item mentions repair or corrective work.
   - "preventive_maintenance" if the item mentions preventive or scheduled maintenance.
3. Sum the costs for each category.
4. Total cost = repair subtotal + preventive_maintenance subtotal.
5. Write numbers as plain decimals (no commas, no dollar signs).
6. Output the JSON object exactly as in Output Format.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add categories other than repair and preventive_maintenance.
- Do not invent costs that are not in the input.
- Do not write numbers with commas or currency symbols.

## Examples

### Example 1
Input:
Site: Harbor Point. Corrective repair of gearbox bearing: 8200. Scheduled preventive maintenance on blades: 3100. Emergency repair of pitch motor: 1750.
Output:
{"site": "Harbor Point", "total_cost": 13050, "breakdown": [{"category": "repair", "cost": 9950}, {"category": "preventive_maintenance", "cost": 3100}]}
