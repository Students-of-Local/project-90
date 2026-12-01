---
name: s0071
description: Estimate operations costs (repairs and preventive maintenance) for a wind energy facility and output an itemized JSON estimate.
---

# Wind Operations Cost Estimate (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"site": "<site name>", "line_items": [{"category": "repair" or "preventive_maintenance", "quantity": <int>, "unit_cost": <number>, "subtotal": <number>}], "contingency": <number>, "total": <number>}

## Steps

1. Copy the site name exactly.
2. For each cost item in the input, create one line item. Category is "repair" or "preventive_maintenance".
3. subtotal = quantity * unit_cost, rounded to 2 decimals.
4. Sum all subtotals to get the base.
5. contingency = base * contingency_percent / 100, rounded to 2 decimals.
6. total = base + contingency, rounded to 2 decimals.
7. Check: total equals base plus contingency.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add fields not in the skeleton.
- Do not convert the percent to a fraction in the output; contingency is a dollar amount.
- Do not round intermediate values except as stated.

## Examples

### Example 1
Input: Site "Harbor Ridge Wind Farm": 3 repairs at 1200.00 each; 10 preventive maintenance visits at 250.50 each; contingency 5%.
Output:
{"site": "Harbor Ridge Wind Farm", "line_items": [{"category": "repair", "quantity": 3, "unit_cost": 1200.0, "subtotal": 3600.0}, {"category": "preventive_maintenance", "quantity": 10, "unit_cost": 250.5, "subtotal": 2505.0}], "contingency": 305.25, "total": 6410.25}
