---
name: s0958
description: Summarize a retail store's purchase, sales, and requisition records into per-type counts, unit totals and dollar totals.
---

# Keep Records of Purchases, Sales, and Requisitions (Project 90)

## Output Format

Return one JSON object, no code fences, no prose:

{"store": "<store name>", "purchases": {"count": N, "units": N, "amount": X}, "sales": {"count": N, "units": N, "amount": X}, "requisitions": {"count": N, "units": N, "amount": X}}

## Steps

1. Copy the store name exactly, keeping its original capitalization (for example `Harbor Supply Co`).
2. Classify each record as purchase, sale, or requisition using the cue words (purchase/bought/PO, sale/sold, requisition/req).
3. For each type: count = number of records of that type; units = sum of quantities; amount = sum of amounts.
4. When writing numbers, keep every digit. Thousands separators are removed, so `233,000` becomes `233000`.
5. Check the three counts add up to the number of records.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a record or count one record twice.
- Do not change the store name's capitalization.
- Do not invent fields that are not in the output skeleton.

## Examples

### Example 1
Input: Store Harbor Supply Co. Purchase Lamp qty 4 $52.50. Sale Lamp qty 2 $40.00. Requisition Bulb qty 6 $9.00.
Output: {"store": "Harbor Supply Co", "purchases": {"count": 1, "units": 4, "amount": 52.5}, "sales": {"count": 1, "units": 2, "amount": 40.0}, "requisitions": {"count": 1, "units": 6, "amount": 9.0}}
