---
name: s1338
description: Record repairs made, time spent, and parts used from a small engine work order.
---

# Record Repairs, Time, and Parts (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"customer": "...", "equipment": "...", "repair_performed": "...", "total_labor_hours": 0.0, "parts_used": [{"part_name": "...", "quantity": 0, "line_total": 0.0}]}

## Steps

1. Copy the customer name exactly as written, with its original capitalization.
2. Copy the equipment model name exactly as written.
3. Copy the repair description as a short phrase.
4. Read the total labor hours as a number.
5. For each part line, copy the part name exactly. Quantity is a whole number.
6. line_total = quantity multiplied by unit price. Round to two decimals.
7. List parts in the order they appear in the work order.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names. "Harbor Supply Co" stays "Harbor Supply Co".
- When a number has thousands separators, keep every digit: 1,250.00 becomes 1250.00.
- Do not invent parts or hours that are not in the input.
- Do not compute a total for parts that are only mentioned as removed.

## Examples

### Example 1
Input:
Work order for Harbor Supply Co. Kestrel 22 Mower. Replaced carburetor and air filter. Labor 1.5 hrs. Parts: carburetor assembly qty 1 at 42.50; air filter qty 2 at 6.25.
Output:
{"customer": "Harbor Supply Co", "equipment": "Kestrel 22 Mower", "repair_performed": "replaced carburetor and air filter", "total_labor_hours": 1.5, "parts_used": [{"part_name": "carburetor assembly", "quantity": 1, "line_total": 42.5}, {"part_name": "air filter", "quantity": 2, "line_total": 12.5}]}

### Example 2
Input:
Customer Ridgeway Farms. Model Tellus 18 Tiller. Spark plug replaced and fuel line cleared. Labor 0.75 hours. Parts: spark plug qty 1 at 4.10.
Output:
{"customer": "Ridgeway Farms", "equipment": "Tellus 18 Tiller", "repair_performed": "spark plug replaced and fuel line cleared", "total_labor_hours": 0.75, "parts_used": [{"part_name": "spark plug", "quantity": 1, "line_total": 4.1}]}
