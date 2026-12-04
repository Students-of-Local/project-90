---
name: s1316
description: List parts needed, estimate costs, and plan work procedures from an RV repair work order.
---

# RV Parts List, Cost Estimate, and Work Plan (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object. No markdown fences, no prose.

```
{"job_id": "<job id>", "parts": [{"part_number": "<number>", "description": "<name>", "quantity": <int>, "line_cost": <number>}], "parts_subtotal": <number>, "labor_cost": <number>, "total_estimate": <number>, "work_steps": ["<step>"]}
```

## Steps

1. Copy `job_id` exactly as written (keep its original capitalization).
2. For every part line in the input, make one entry in `parts`. Keep the part number and description exactly as written, with original capitalization.
3. `line_cost` = quantity x unit price.
4. `parts_subtotal` = sum of all `line_cost` values.
5. `labor_cost` = labor hours x labor rate.
6. `total_estimate` = parts_subtotal + labor_cost.
7. `work_steps`: write the steps in order from the list below. Use only these values, one per step, in this order: `Inspect`, `Order parts`, `Remove component`, `Replace component`, `Test`, `Reassemble`, `Road test`, `Close out`. Include `Order parts` only when parts appear in the input. Include `Replace component` only when the work category is `replacement`.

## Number Rules

- Remove thousands separators and keep every digit: `1,250` becomes `1250`.
- Write money with at most two decimal places.
- Write `quantity` as an integer.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a part line, even when its quantity is 1.
- Do not change the capitalization of job ids, part numbers or descriptions.
- Do not add parts that are not in the input.
- Do not use the word cues as enum values; `work_steps` uses only the listed step names.

## Examples

### Example 1
Input: Work order WO-1020. Repair awning. 2.5 labor hours at 80 per hour. Parts: AX-77 Awning arm, 2 at 35.5 each.
Output:
{"job_id": "WO-1020", "parts": [{"part_number": "AX-77", "description": "Awning arm", "quantity": 2, "line_cost": 71.0}], "parts_subtotal": 71.0, "labor_cost": 200.0, "total_estimate": 271.0, "work_steps": ["Inspect", "Order parts", "Remove component", "Replace component", "Test", "Reassemble", "Road test", "Close out"]}

### Example 2
Input: Work order Harbor Supply Co job WO-2210. Inspection only, 1.0 labor hour at 65. No parts.
Output:
{"job_id": "WO-2210", "parts": [], "parts_subtotal": 0.0, "labor_cost": 65.0, "total_estimate": 65.0, "work_steps": ["Inspect", "Test", "Close out"]}
