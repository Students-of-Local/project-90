---
name: s0071
description: Estimate operations costs (repairs and preventive maintenance) for a wind energy site and return a JSON cost breakdown with a total.
---

# Wind Operations Cost Estimate (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object, no markdown fences, no prose:

{"items": [{"name": "<text>", "category": "repair" or "preventive maintenance", "line_cost": <number>}], "total_cost": <number>}

## Steps

1. Read every line item in the input. Each has a name, a category, a quantity and a unit cost.
2. For each item compute line_cost = quantity * unit_cost. Use the input numbers exactly.
3. Copy the name exactly as written in the input.
4. Set category to "repair" or "preventive maintenance" as stated in the input.
5. total_cost = sum of all line_cost values.
6. Round every number to two decimal places.
7. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add items that are not in the input.
- Do not drop items with quantity 1.
- Do not write numbers as strings.
- Do not change the name spelling or capitalization.

## Examples

### Example 1
Input:
Items:
- Gearbox oil change, preventive maintenance, quantity 2, unit cost 450.00
- Blade crack repair, repair, quantity 1, unit cost 1200.50
Output:
{"items": [{"name": "Gearbox oil change", "category": "preventive maintenance", "line_cost": 900.00}, {"name": "Blade crack repair", "category": "repair", "line_cost": 1200.50}], "total_cost": 2100.50}

### Example 2
Input:
Items:
- Bolt torque inspection, preventive maintenance, quantity 3, unit cost 75.25
Output:
{"items": [{"name": "Bolt torque inspection", "category": "preventive maintenance", "line_cost": 225.75}], "total_cost": 225.75}
