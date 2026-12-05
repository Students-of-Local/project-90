---
name: s1074
description: Read a stock movement log plus transfer form header and complete the inventory transfer form as one JSON object (status, posted quantity and value per row, totals, debit/credit accounts, sign-off).
---

# Inventory Transfer Form (Project 90, <= 3B Tier)

The input is a stock movement log with a form header. Output ONE JSON object. No ``` fences, no extra words.

## Output Format

{
  "form_no": "<form number>",
  "form_date": "<date>",
  "from_location": "<issuing location name>",
  "to_location": "<receiving location name>",
  "debit_account": "<GL code of the RECEIVING location>",
  "credit_account": "<GL code of the ISSUING location>",
  "lines": [
    {"item_code": "<code>", "status": "<status>", "qty_to_post": 0, "line_value": 0.0}
  ],
  "lines_posted": 0,
  "total_units": 0,
  "total_value": 0.0,
  "supervisor_signoff": "required"
}

`lines` has one entry for EVERY log row, in the same order as the log. Never drop or reorder rows.

## Steps

1. Header: copy form number, date, issuing and receiving location names, and the two GL codes. Copy character for character, keep capitals (`Harbor Supply Co Annex`, `cb-220`). Leave out `GL`, parentheses and labels.
2. Note the sign-off limit (a dollar amount).
3. For each log row, read: item code, type, qty, unit cost, on hand, reorder point. Remove thousands commas keeping every digit (`1,200` -> `1200`, `12,500` -> `12500`). Drop the `$` sign.
4. Pick status and qty_to_post, using the FIRST rule that fits:
   - Type is not a transfer -> status `not_a_transfer`, qty_to_post 0.
     Transfer = `XFER`, `transfer`, `moved to`.
     NOT transfers: `SCRAP`, `scrapped`, `write-off`, `RTV`, `returned to vendor`, `CNT-ADJ`, `cycle count adjustment`.
   - qty is MORE than on hand -> status `short_stock`, qty_to_post = on hand (post only what exists).
   - on hand minus qty is LESS than the reorder point -> status `reorder_needed`, qty_to_post = qty.
     (If it equals the reorder point exactly, it is NOT reorder_needed.)
   - Otherwise -> status `ok`, qty_to_post = qty.
5. line_value = qty_to_post x unit cost, 2 decimals. If qty_to_post is 0, line_value is 0.0.
6. Totals:
   - lines_posted = how many rows have qty_to_post above 0.
   - total_units = sum of all qty_to_post.
   - total_value = sum of all line_value, 2 decimals.
7. supervisor_signoff = `required` only if total_value is GREATER than the limit. Equal to the limit or less = `not_required`.
8. debit_account is the receiving location's GL code. credit_account is the issuing location's GL code. Do not swap.
9. Check: lines count equals log row count; totals match the lines; output is valid JSON.

## Status meanings (exact)

- `ok`: a transfer with enough stock and stock stays at or above reorder point.
- `reorder_needed`: a transfer posted in full, but stock left is below reorder point.
- `short_stock`: a transfer where qty is more than on hand; only on-hand units are posted.
- `not_a_transfer`: scrap, vendor return or count adjustment; nothing is posted.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not post scrap, RTV or count adjustment rows. They stay in `lines` with `not_a_transfer`.
- Do not use qty for a short_stock row; use on hand.
- Do not write numbers as strings. `200` not `"200"`.
- Do not add keys that are not shown.
- Do not change item code capitalization.

## Example

Input:
HARBOR SUPPLY CO - STOCK MOVEMENT LOG
Transfer form no: TF-20417    Date: 2025-03-14
Issuing location: Main Store (GL 1310-02)
Receiving location: Assembly Line 2 (GL 1320-05)
Supervisor sign-off needed when form total is over $500.00

Item     Description     Type    Qty  Unit cost  On hand  Reorder pt
BK-1001  Hex bolt M8     XFER    200  0.35         900     300
PL-2040  Pallet wrap     XFER     40  6.50          50      20
GS-3302  Safety gloves   SCRAP    12  2.10          80      30
LB-7710  Label roll      XFER     90  4.00          60      10

Work:
- BK-1001: 900-200=700, not below 300 -> ok, post 200, value 70.0.
- PL-2040: 50-40=10, below 20 -> reorder_needed, post 40, value 260.0.
- GS-3302: scrap -> not_a_transfer, post 0, value 0.0.
- LB-7710: 90 is more than 60 -> short_stock, post 60, value 240.0.
- lines_posted 3, total_units 300, total_value 570.0, which is over 500.00 -> required.

Output:
{"form_no": "TF-20417", "form_date": "2025-03-14", "from_location": "Main Store", "to_location": "Assembly Line 2", "debit_account": "1320-05", "credit_account": "1310-02", "lines": [{"item_code": "BK-1001", "status": "ok", "qty_to_post": 200, "line_value": 70.0}, {"item_code": "PL-2040", "status": "reorder_needed", "qty_to_post": 40, "line_value": 260.0}, {"item_code": "GS-3302", "status": "not_a_transfer", "qty_to_post": 0, "line_value": 0.0}, {"item_code": "LB-7710", "status": "short_stock", "qty_to_post": 60, "line_value": 240.0}], "lines_posted": 3, "total_units": 300, "total_value": 570.0, "supervisor_signoff": "required"}
