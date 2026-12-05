---
name: s0958
description: Turn a retail store's daily stock log (vendor deliveries, register sales, stock requisitions) into one JSON record with each document's kind and dollar amount, three ledger totals and the net unit change.
---

# Keep Records of Purchases, Sales and Requisitions (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences. No words before or after.

{"store":"<store name>","entries":[{"doc_no":"<doc number>","kind":"purchase","amount":0.00}],"purchases_total":0.00,"sales_total":0.00,"requisitions_total":0.00,"net_units":0}

- `entries` has one object per document line, in the same order as the log.
- Each entry has exactly 3 keys: `doc_no`, `kind`, `amount`.
- `kind` is exactly one of: `purchase`, `sale`, `requisition`.

## Steps

1. Copy the store name from the log header exactly (keep capitals), for example `Maple Court Outfitters`.
2. Go line by line. For each document line copy the document number exactly, for example `PO-2210`.
3. Decide `kind` from the WORDS on that line, not from the number prefix:
   - `purchase`: the line says "purchase received from" or "vendor delivery from" (stock bought from a vendor).
   - `sale`: the line says "sale at register to" or "sold to" (stock sold to a customer).
   - `requisition`: the line says "requisition issued to" or "stock requisition for" (stock handed to a store department; no customer pays).
4. Read the quantity and the unit price. Remove thousands commas, keeping every digit: `1,200` becomes `1200`, `1,249.99` becomes `1249.99`. Ignore the `$` sign.
5. `amount` = quantity x unit price, written with 2 decimals (24 x 12.50 = 300.00).
6. `purchases_total` = add the amounts of all `purchase` entries. `sales_total` = add all `sale` amounts. `requisitions_total` = add all `requisition` amounts. A kind with no entries has total 0.
7. `net_units` = (units of purchase lines) minus (units of sale lines) minus (units of requisition lines). It is a whole number and can be negative.
8. Check: every log line has exactly one entry; the three totals add the right entries; numbers are JSON numbers, not strings.

## Traps (Do Not Do These)

- Do not decide kind from the prefix (PO-, S-, RQ-, REQ-). A line's words decide.
- A requisition is NOT a sale. It is stock issued to a department, so it goes in `requisitions_total` and lowers `net_units`.
- Do not put quotes around numbers. Do not write `$` or commas inside numbers.
- Do not skip, merge, reorder or invent lines. Do not change the capitalization of names or numbers.
- Do not add keys such as party, item or date to the answer.

## Example

Input:
Store: Maple Court Outfitters
Daily stock log
PO-2210 | purchase received from Harbor Supply Co | Canvas tote | 24 x $12.50
S-8841 | sale at register to Walk-in customer | Canvas tote | 2 x $29.99
RQ-0317 | stock requisition for Window Display | Canvas tote | 3 x $12.50
PO-2211 | vendor delivery from Delta Textile Ltd | Wool scarf | 1,200 x $4.75

Work:
- PO-2210 purchase 24 x 12.50 = 300.00
- S-8841 sale 2 x 29.99 = 59.98
- RQ-0317 requisition 3 x 12.50 = 37.50
- PO-2211 purchase 1200 x 4.75 = 5700.00
- purchases_total 300.00 + 5700.00 = 6000.00
- net_units 24 + 1200 - 2 - 3 = 1219

Output:
{"store":"Maple Court Outfitters","entries":[{"doc_no":"PO-2210","kind":"purchase","amount":300.00},{"doc_no":"S-8841","kind":"sale","amount":59.98},{"doc_no":"RQ-0317","kind":"requisition","amount":37.50},{"doc_no":"PO-2211","kind":"purchase","amount":5700.00}],"purchases_total":6000.00,"sales_total":59.98,"requisitions_total":37.50,"net_units":1219}
