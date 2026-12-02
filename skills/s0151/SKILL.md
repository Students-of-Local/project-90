---
name: s0151
description: Turn an online store order export and expense ledger into one JSON object of revenue, fees, expenses and profit.
---

# Online Store Revenue and Expenses (Project 90, <= 3B Tier)

The input is a store report: an order table (order id, quantity, unit price, status), a marketplace fee percent, and an expense ledger. The layout may vary. Reply with ONE JSON object and nothing else.

## Output Format

No markdown fences. No prose. Exactly these 8 keys, in this order:

{"gross_sales": 0.00, "refunds": 0.00, "net_revenue": 0.00, "marketplace_fees": 0.00, "other_expenses": 0.00, "total_expenses": 0.00, "net_profit": 0.00, "units_sold": 0}

All money values are plain numbers with 2 decimals (no $ sign, no commas). units_sold is a whole number.

## Steps

1. For every order row compute line value = quantity x unit price.
2. Group the rows by status:
   - Shipped (or Delivered): counts as a sale.
   - Refunded: counts as a sale AND as a refund.
   - Cancelled (or voided): ignore completely.
3. gross_sales = sum of line values of shipped rows + refunded rows.
4. refunds = sum of line values of refunded rows.
5. net_revenue = gross_sales - refunds (this equals the shipped rows only).
6. marketplace_fees = fee percent / 100 x net_revenue, rounded to 2 decimals.
7. other_expenses = sum of ledger rows (ads, postage/shipping labels, software/bookkeeping app, etc.). SKIP any row that is an owner draw or owner transfer: it is not an expense.
8. total_expenses = marketplace_fees + other_expenses.
9. net_profit = net_revenue - total_expenses (use a minus sign if negative).
10. units_sold = sum of quantity on shipped rows only (not refunded, not cancelled).
11. Re-check: net_revenue = gross_sales - refunds; total_expenses = marketplace_fees + other_expenses; net_profit = net_revenue - total_expenses.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any text.
- Do not count cancelled orders anywhere.
- Do not count owner draws as expenses.
- Do not count refunded units in units_sold.
- Charge the fee on net_revenue, not on gross_sales.
- Do not add keys, and do not write numbers as strings.

## Example

Input:
Store: Juniper Lane Goods   Period: March 2025
order_id | qty | unit price | status
A-1001 | 2 | 12.50 | Shipped
A-1002 | 1 | 40.00 | Refunded
A-1003 | 3 | 9.00 | Cancelled
A-1004 | 4 | 5.25 | Shipped
Marketplace fee: 10% of net revenue.
Ledger: Ads 30.00; Postage labels 18.40; Owner draw 100.00; Bookkeeping app 12.00

Work:
- Shipped: 2 x 12.50 = 25.00; 4 x 5.25 = 21.00 -> 46.00. Refunded: 40.00. Cancelled: ignored.
- gross_sales = 46.00 + 40.00 = 86.00; refunds = 40.00; net_revenue = 46.00
- marketplace_fees = 10% x 46.00 = 4.60
- other_expenses = 30.00 + 18.40 + 12.00 = 60.40 (owner draw skipped)
- total_expenses = 4.60 + 60.40 = 65.00; net_profit = 46.00 - 65.00 = -19.00
- units_sold = 2 + 4 = 6

Output:
{"gross_sales": 86.00, "refunds": 40.00, "net_revenue": 46.00, "marketplace_fees": 4.60, "other_expenses": 60.40, "total_expenses": 65.00, "net_profit": -19.00, "units_sold": 6}
