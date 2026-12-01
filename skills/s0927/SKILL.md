---
name: s0927
description: Turn a list of cleaning and maintenance needs into a structured supply requisition with item, quantity and unit.
---

# Requisition Cleaning Supplies or Equipment (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"requisition": [{"item": "<name>", "quantity": <integer>, "unit": "<unit>"}]}

## Steps

1. Read the input. Find every supply or equipment item needed for cleaning or maintenance.
2. For each item, copy its name exactly as stated.
3. Copy its quantity as an integer. Copy its unit exactly as stated.
4. Keep the items in the order they appear in the input.
5. Do not add items that are not in the input.
6. Check that every entry has item, quantity and unit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add prose before or after the JSON.
- Do not invent quantities or units.
- Do not write quantities as strings.

## Examples

### Example 1
Input:
Need 4 bottles of floor disinfectant and 6 units of microfiber mop heads.
Output:
{"requisition": [{"item": "floor disinfectant", "quantity": 4, "unit": "bottles"}, {"item": "microfiber mop heads", "quantity": 6, "unit": "units"}]}
