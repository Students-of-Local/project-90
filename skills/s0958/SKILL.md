---
name: s0958
description: Post a retail store's daily purchases, sales, requisitions and voids into a JSON record book with amounts, ledger totals and closing stock.
---

# Retail Records: Purchases, Sales, Requisitions (Project 90, <= 3B Tier)

You get a store record sheet: an opening stock list and a list of documents.
You keep the records: post every document to the right book, total each book,
and work out closing stock. Reply with ONE JSON object and nothing else.

## Output Format (exact keys, exact order)

    {"store": "...",
     "entries": [
       {"doc_no": "...", "counterparty": "...", "record_type": "purchase", "amount": 0.00}
     ],
     "purchases_total": 0.00,
     "sales_total": 0.00,
     "requisitions_total": 0.00,
     "void_count": 0,
     "closing_stock": [
       {"sku": "...", "closing_on_hand": 0, "stock_flag": "ok"}
     ]}

No ``` fences. No comments. No extra keys.

## Steps

1. `store` = the store name from the heading, copied character for character
   (example: `Harbor Supply Co`). Leave out the date.
2. Make one entry per document line, in the SAME ORDER as the sheet. Never skip,
   merge or re-sort lines. Ignore notes that are not document lines.
3. For each line copy `doc_no` (like `RCV-3001`) and `counterparty` (the vendor,
   register or department name, like `Delta Wholesale`, `Register 2`,
   `Housewares Dept`) exactly as printed, with the original capitals.
4. Choose `record_type` by this rule, checking VOID first:
   - `void`: the line says VOID, voided or cancelled. This wins over everything.
   - `purchase`: goods came IN from a vendor (received from, RCV, vendor receipt, against PO).
   - `sale`: goods sold to a customer (register sale, POS, sales ticket).
   - `requisition`: goods issued OUT to a department or store use (requisition, REQ,
     issued to). A requisition is NOT a sale.
5. `amount` = qty x unit amount (unit cost or unit price printed on the line),
   rounded to 2 decimals. A `void` has amount 0.
   Remove thousands separators keeping every digit: `1,200` becomes `1200`
   (one comma = three more digits), `2,500.75` becomes `2500.75`.
6. Totals: `purchases_total` = sum of amounts of purchase entries; `sales_total` = sum
   of sale entries; `requisitions_total` = sum of requisition entries. `void_count` =
   number of void entries. A type with no entries has total 0.
7. `closing_stock`: one row per sku of the opening stock list, same order.
   `closing_on_hand` = opening on hand + purchase qty - sale qty - requisition qty
   for that sku. Void lines change nothing. The result can be negative.
8. `stock_flag` (exact rules, they differ from everyday meaning):
   - `short`: ONLY when closing_on_hand is below 0.
   - `reorder`: closing_on_hand is 0 or more AND at most the reorder point
     (equal to the reorder point counts as `reorder`).
   - `ok`: closing_on_hand is above the reorder point.
9. Check before answering: same number of entries as document lines; totals match
   the entries; every sku of the stock list appears once in closing_stock.

## Traps (Do Not Do These)

- Do not count a requisition as a sale or a sale as a purchase.
- Do not subtract or add a void line in stock, and do not put its price in a total.
- Do not change names: `Register 2` stays `Register 2`, not `register 2`.
- Do not write `$` or commas inside numbers. Do not write strings for numbers.
- Do not drop lines that look odd (qty in a note, line out of order). Post them.
- Do not add keys such as description or notes.

## Example

Input:

    Harbor Supply Co - Daily Stock Record, 14 Mar
    OPENING STOCK (sku / on hand / reorder at)
    A100 | 40 | 10
    B200 | 12 | 12
    DOCUMENTS
    RCV-3001 | received from Delta Wholesale | A100 | qty 20 | cost 4.50
    POS-5120 | register sale, Register 2 | B200 | qty 3 | price 9.99
    REQ-0777 | stock requisition, Housewares Dept | A100 | qty 5 | cost 4.50
    POS-5121 | register sale, Register 1 | A100 | qty 2 | price 7.25 | VOID

Work: RCV-3001 purchase 20 x 4.50 = 90.00. POS-5120 sale 3 x 9.99 = 29.97.
REQ-0777 requisition 5 x 4.50 = 22.50. POS-5121 void, amount 0.
A100: 40 + 20 - 5 = 55, above 10, ok. B200: 12 - 3 = 9, at most 12, reorder.

Output:

    {"store": "Harbor Supply Co", "entries": [{"doc_no": "RCV-3001", "counterparty": "Delta Wholesale", "record_type": "purchase", "amount": 90.0}, {"doc_no": "POS-5120", "counterparty": "Register 2", "record_type": "sale", "amount": 29.97}, {"doc_no": "REQ-0777", "counterparty": "Housewares Dept", "record_type": "requisition", "amount": 22.5}, {"doc_no": "POS-5121", "counterparty": "Register 1", "record_type": "void", "amount": 0}], "purchases_total": 90.0, "sales_total": 29.97, "requisitions_total": 22.5, "void_count": 1, "closing_stock": [{"sku": "A100", "closing_on_hand": 55, "stock_flag": "ok"}, {"sku": "B200", "closing_on_hand": 9, "stock_flag": "reorder"}]}

### Example 2 (negative stock, thousands separators)

Stock line `D410 | 1,200 | 200` becomes opening 1200, reorder 200.
Line `REQ-1102 | issued to Receiving Dock | D410 | qty 1,000 | cost 0.35` is a
requisition of 1000 units, amount 350.0. Then `RCV-2290 | received from North
Fastener Ltd | D410 | qty 300 | cost 0.31` adds 300 (amount 93.0): closing =
1200 - 1000 + 300 = 500, above 200, so `ok`. If a sku ended at -2 it is `short`.
