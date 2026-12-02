---
name: s1023
description: Route a customer order for merchandise or materials to the correct fulfillment department and summarize it.
---

# Take Orders and Route to Departments (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no prose, no fences:

{"customer": "<customer name>", "order_ref": "<order ref>", "department": "<department>", "line_count": <integer>, "total": <number>}

## Steps

1. Find the customer name and order reference. Copy them character for character with their original capitalization, for example `Harbor Supply Co` and `PO-44817`.
2. Decide the category. If the request says merchandise, finished goods or retail, the category is merchandise. If it says materials, raw stock or supplies, the category is materials.
3. Set department: merchandise goes to `merchandise_fulfillment`; materials goes to `materials_fulfillment`.
4. Count the line items. `line_count` is the number of item lines, not the sum of quantities.
5. Compute total = sum of (quantity * unit_price) over all lines. Keep the exact decimal value. Do not round to whole dollars.
6. When removing thousands separators, keep every digit: `233,000` becomes `233000`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the customer name or order reference capitalization.
- Do not use the quantity sum as line_count.
- Do not send materials requests to merchandise_fulfillment.

## Examples

### Example 1
Input: Harbor Supply Co requests materials under PO-44817: 40 copper wire 12 gauge at 3.5 each, 12 steel brackets at 2.25 each.
Output: {"customer": "Harbor Supply Co", "order_ref": "PO-44817", "department": "materials_fulfillment", "line_count": 2, "total": 167.0}

### Example 2
Input: Mercer Retail, order MR-1203, finished merchandise: 5 jackets at 40.0 each.
Output: {"customer": "Mercer Retail", "order_ref": "MR-1203", "department": "merchandise_fulfillment", "line_count": 1, "total": 200.0}
