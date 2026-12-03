---
name: s1316
description: List parts needed, estimate parts and labor cost with tax, and state the work procedure in order, from an RV service work order.
---

# RV Service Parts, Cost and Procedure (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: parts_needed, parts_subtotal, labor_cost, tax_amount, total_cost, procedure. No markdown fences, no prose.

## Steps

1. Read the parts table. For each part, copy part_number and part_name exactly as written, with original capitalization.
2. For each part, line_total = quantity x unit_price.
3. parts_subtotal = sum of all line_total values.
4. labor_cost = labor_hours x labor_rate.
5. tax_amount = parts_subtotal x tax_rate / 100 (the tax applies to parts only).
6. total_cost = parts_subtotal + labor_cost + tax_amount.
7. procedure: copy every step, in the same order, with its step_no and action text.
8. Round every money value to 2 decimal places.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not apply tax to labor.
- Do not change part names or part numbers; keep original capitalization.
- When a number has thousands separators, drop only the commas and keep every digit.
- Do not skip or merge procedure steps.

## Examples

### Example 1
Input facts: parts = [Water pump assembly, WP-4410-B, qty 1, 84.5], [Gasket set, GS-220, qty 2, 12.25]; labor 2.5 h at 95; tax 6%; steps 1 Drain coolant from the lines, 2 Replace the water pump.
Output:
{"parts_needed":[{"part_number":"WP-4410-B","part_name":"Water pump assembly","quantity":1,"line_total":84.5},{"part_number":"GS-220","part_name":"Gasket set","quantity":2,"line_total":24.5}],"parts_subtotal":109.0,"labor_cost":237.5,"tax_amount":6.54,"total_cost":353.04,"procedure":[{"step_no":1,"action":"Drain coolant from the lines"},{"step_no":2,"action":"Replace the water pump"}]}
