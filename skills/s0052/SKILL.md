---
name: s0052
description: Extract currency and line items from a clinical research budget; render.py computes totals and percent used.
---

# Clinical Research Budget Summary

You do NOT do any arithmetic. You only copy the currency and every line item's planned and disbursed numbers. A script adds them up.

## Output format

Reply with ONLY this JSON (no prose, no totals):

{"currency": "<USD|EUR|GBP>", "line_items": [{"planned": <number>, "disbursed": <number>}, ...]}

## Steps

1. Find the currency code in the header. It appears as "(GBP)", "[USD]", "Unit: EUR" or "Currency: GBP". Copy it as the 3-letter code.
2. Go through the input line by line. Every line item (bullet, arrow line, or [Item: ...] line) gives exactly ONE object in line_items, in the same order. Do not skip any item and do not merge items.
3. In each line item, the planned number is the one labelled Budget, Planned, Planned allocation or Planned amount. The disbursed number is the one labelled Disbursed, Actual disbursement or Disbursed amount.
4. Copy the numbers exactly as written. Do not swap planned and disbursed. Do not add the numbers yourself.
5. Numbers are plain JSON numbers (no quotes, no currency symbols).
6. The title line is not a line item.

## Traps

- Do not output total_planned, total_disbursed, remaining_balance or percent_used. The script computes them.
- The number of objects in line_items must equal the number of items in the input.
- Do not invent items. Do not add other keys.
- If the reply is rejected, read the FIX line and resend a corrected JSON.

## Example

Input:
Monthly Site Disbursement Report [USD]:
* Rent (Budget: 1000, Disbursed: 400)
* Supplies (Budget: 2500, Disbursed: 1250)

Reply:
{"currency": "USD", "line_items": [{"planned": 1000, "disbursed": 400}, {"planned": 2500, "disbursed": 1250}]}

The script then outputs the final answer:
{"currency": "USD", "total_planned": 3500, "total_disbursed": 1650, "remaining_balance": 1850, "percent_used": 47.14}
