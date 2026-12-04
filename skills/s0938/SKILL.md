---
name: s0938
description: Post a funeral home family account ledger with running balances, prepare the account totals and status, and decide which merchandise to reorder, as one JSON object.
---

# Funeral Home Records, Account and Merchandise Order (Project 90, <= 3B Tier)

The input is a packet with two parts: (A) a family account statement, (B) a merchandise stock count sheet.
You do three jobs: maintain the financial record (ledger), prepare the account (totals), order merchandise.

## Output Format

Reply with ONE JSON object. No ``` fences. No other text. Skeleton:

{"account_holder":"NAME",
"ledger":[
{"entry_ref":"REF","entry_type":"charge","amount":0,"running_balance":0}
],
"total_charges":0,"total_payments":0,"total_credits":0,"balance":0,
"account_status":"balance_due",
"orders":[
{"item_name":"ITEM","decision":"order","order_qty":0,"line_cost":0}
],
"total_order_cost":0}

One ledger row per statement line, one orders row per stock row, both in the order printed.

## Steps

1. account_holder: the family name from the statement heading, copied character for character
   (keep capitals), without the words ACCOUNT STATEMENT and without dashes.
2. Numbers: drop `$`, drop commas, drop cents. `$1,850` becomes 1850. `$12,400.00` becomes 12400
   (each comma hides three digits: keep all of them). Amounts are always positive,
   even if printed in parentheses or with a minus sign.
3. Ledger. Go through the statement lines top to bottom. Skip headings, blank lines and any printed
   subtotal or total (you will compute your own). For each line copy the reference exactly
   (for example `SV-101`) and choose entry_type:
   - charge = goods, services, or a cash advance item (flowers, certificates, newspaper notices)
     paid out for the family and billed to them. Words: charge, billed, cash advance.
   - payment = money received. Words: payment received, paid by, deposit received.
   - credit = discount, write-off, credit memo. It lowers the balance but no money came in.
     Here credit does NOT mean a credit card payment.
   The type may be in a Type column, in a section heading (CHARGES / PAYMENTS), or in the line words.
4. running_balance: start at 0. charge: add the amount. payment: subtract. credit: subtract.
   Write the new balance on each row. It can go below 0 (write the minus sign).
5. Totals: total_charges = sum of charge amounts. total_payments = sum of payment amounts.
   total_credits = sum of credit amounts. balance = total_charges - total_payments - total_credits.
   The last running_balance must equal balance.
6. account_status (exact rule): balance above 0 is balance_due. balance exactly 0 is paid_in_full.
   balance below 0 is overpaid.
7. Orders. For EVERY stock row copy item_name exactly. Find on_hand (Count / On hand),
   reorder_point (Reorder at / Min), par_level (Stock up to / Par / Max), unit_cost.
   - If on_hand is LESS THAN OR EQUAL TO reorder_point (equal counts!): decision "order",
     order_qty = par_level - on_hand, line_cost = order_qty * unit_cost.
   - Otherwise: decision "hold", order_qty 0, line_cost 0. (hold = do not order; the row stays in the list.)
8. total_order_cost = sum of all line_cost.
9. Check before answering: every ledger row present, every stock row present, last running_balance
   equals balance, total_order_cost equals the sum of line_cost values.

## Traps (Do Not Do These)

- Do not use the printed totals or a printed balance; compute from the lines.
- Do not drop held items or skip ledger lines.
- Do not subtract a charge or add a payment.
- Do not order when on_hand is above reorder_point. Do order when it is equal.
- Do not use the supplier name or the funeral home name as account_holder.
- Do not write $ signs, commas or quotes around numbers.

## Example

Input:
HARBOR LANE FUNERAL HOME
ACCOUNT STATEMENT - Delacroix Family
Ref      Description                         Type              Amount
SV-101   Professional services               charge            $2,400
SV-102   18ga steel casket                   charge            $1,850
CA-103   Death certificates                  cash advance      $75
PM-201   Deposit received 03/02              payment received  $1,500
CR-301   Hardship discount                   discount          $200

STOCK COUNT - supplier: Harbor Supply Co
Item                  On hand  Reorder at  Stock up to  Unit cost
Oak Casket Model 7    1        2           5            $1,200
Cloth-Covered Casket  4        2           4            $640
Bronze Urn            2        2           6            $95

Work: balances 2400, 4250, 4325, 2825, 2625. Charges 2400+1850+75=4325. Payments 1500. Credits 200.
Balance 4325-1500-200=2625 (above 0, balance_due).
Oak Casket Model 7: 1<=2 order 5-1=4, cost 4800. Cloth-Covered Casket: 4>2 hold.
Bronze Urn: 2<=2 order 6-2=4, cost 380. Total 5180.

Output:
{"account_holder":"Delacroix Family",
"ledger":[
{"entry_ref":"SV-101","entry_type":"charge","amount":2400,"running_balance":2400},
{"entry_ref":"SV-102","entry_type":"charge","amount":1850,"running_balance":4250},
{"entry_ref":"CA-103","entry_type":"charge","amount":75,"running_balance":4325},
{"entry_ref":"PM-201","entry_type":"payment","amount":1500,"running_balance":2825},
{"entry_ref":"CR-301","entry_type":"credit","amount":200,"running_balance":2625}
],
"total_charges":4325,"total_payments":1500,"total_credits":200,"balance":2625,
"account_status":"balance_due",
"orders":[
{"item_name":"Oak Casket Model 7","decision":"order","order_qty":4,"line_cost":4800},
{"item_name":"Cloth-Covered Casket","decision":"hold","order_qty":0,"line_cost":0},
{"item_name":"Bronze Urn","decision":"order","order_qty":4,"line_cost":380}
],
"total_order_cost":5180}
