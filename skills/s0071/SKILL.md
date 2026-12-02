---
name: s0071
description: Extract cost line items for a wind energy site; a script sums them into a total and per-category breakdown.
---

# Wind Energy Operations Cost Estimate

You do NOT add anything up. You only list every line item with its category and amount. A script (render.py) does the sums.

## Output Format

Return ONLY one JSON object, no prose:

{"site": "<site name>", "breakdown": [{"category": "repair", "cost": <number>}, {"category": "preventive_maintenance", "cost": <number>}]}

`breakdown` has ONE entry per line item in the input, in the input order. Do not merge items. Do not add a total.

## Steps

1. Copy the site name exactly from "Site: ..." (up to the first period).
2. Go through the "Line items" list one item at a time (items are separated by `;`). For each item:
   - category "repair" if the item says repair, corrective, or corrective repair.
   - category "preventive_maintenance" if it says preventive, preventive maintenance, or scheduled maintenance.
   - cost = the amount in that item, copied digit by digit, as a plain number: remove `$`, commas, and the word dollars. `$4,700.68` becomes 4700.68.
3. Ignore the "Note:" sentence. It is not a cost item. Never use numbers from the note (such as turbine numbers).
4. Number of breakdown entries must equal the number of line items.
5. If a reply is rejected, read the FIX line and correct it.

## Traps

- Do not sum, and do not skip or merge items.
- Do not change digits of an amount.
- No markdown fences, no commas or currency symbols in numbers.

## Example

Input:
Site: Harbor Point. Operations ledger for the period. Line items: $8,200.50 for corrective repair; $3,100 for scheduled maintenance; repair cost 1750.25 dollars. Note: Crane rental.

Output:
{"site": "Harbor Point", "breakdown": [{"category": "repair", "cost": 8200.5}, {"category": "preventive_maintenance", "cost": 3100}, {"category": "repair", "cost": 1750.25}]}
