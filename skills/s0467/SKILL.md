---
name: s0467
description: Review a completed construction drawing set and cost estimate for accuracy and standards conformity; output a JSON verdict.
---

# Construction Drawing and Estimate Review (s0467)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"drawing_id": "<id>", "verdict": "accurate" or "discrepancies_found", "estimate_total": <number>, "discrepancy_count": <integer>, "discrepancies": [{"category": "drawing" | "estimate" | "standard", "item": "wiring" | "panel" | "outlet" | "fixture" | "line_item"}]}

## Steps

1. Read the drawing identifier and copy it exactly into drawing_id.
2. Read the stated estimate total and copy it into estimate_total as a number.
3. Recompute the sum of the line items. If it differs from the stated total, add one discrepancy with category "estimate" and item "line_item".
4. Check each drawing note against the standards the input cites. Each conflict adds one discrepancy with category "standard" and the matching item.
5. Each drawing error (for example a missing outlet or wrong panel size) adds one discrepancy with category "drawing" and the matching item.
6. Set discrepancy_count to the length of the discrepancies list.
7. Set verdict to "accurate" if the list is empty, otherwise "discrepancies_found".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the output format.
- Do not invent discrepancies the input does not support.
- Do not write the total with currency symbols; use a plain number.

## Examples

### Example 1
Input: Drawing DWG-114. Stated total 12500.0. Line items sum to 12500.0. No standard conflicts. No drawing errors.
Output:
{"drawing_id": "DWG-114", "verdict": "accurate", "estimate_total": 12500.0, "discrepancy_count": 0, "discrepancies": []}

### Example 2
Input: Drawing DWG-207. Stated total 8300.5. Line items sum to 8350.5. Outlet count missing on sheet 3.
Output:
{"drawing_id": "DWG-207", "verdict": "discrepancies_found", "estimate_total": 8300.5, "discrepancy_count": 2, "discrepancies": [{"category": "estimate", "item": "line_item"}, {"category": "drawing", "item": "outlet"}]}
