---
name: s0151
description: From an online store's order export and expense ledger, compute per-order line totals, sales, refunds, net revenue, expenses by category, total expenses and net profit as one JSON object.
---

# Online Store Revenue, Sales and Expenses (Project 90, <= 3B Tier)

The input is a store report: a header with the store name, an order export
(order id, item, quantity, unit price, discount, status) and an expense ledger
(memo, category or type, amount). Layouts vary: CSV, table, or one line per row;
columns may be in any order, amounts may look like `$1,234.50`.

## Output Format

Reply with ONE JSON object only. No markdown fences, no words before or after.
Numbers are plain: no `$`, no commas, no quotes. At most 2 decimals.

{"store": "<store name>",
 "orders": [{"order_id": "<id>", "status": "completed", "line_total": 0.0}],
 "sales": 0.0, "refunds": 0.0, "revenue": 0.0,
 "expenses": {"product_cost": 0.0, "shipping": 0.0, "platform_fees": 0.0,
              "advertising": 0.0, "other": 0.0},
 "total_expenses": 0.0, "net_profit": 0.0}

`orders` has one entry for EVERY order line, in the same order as the input
(cancelled ones too). Keys must be exactly these, in this order.

## Steps

1. `store`: copy the store name exactly, same capitalization and suffix
   (`Harbor Supply Co`, not `harbor supply`).
2. For each order line, in input order:
   - `order_id`: copy exactly (`A-1001`).
   - `line_total` = quantity x unit_price - discount. Discount is dollars off the
     whole line (blank or `-` means 0). Do not multiply the discount by quantity.
   - `status`: pick by the word in the input:
     - `completed`: Shipped, Delivered, Paid, Completed, Fulfilled
     - `cancelled`: Cancelled, Canceled, Voided
     - `refunded`: Refunded, Returned, Refund issued
     ("Paid" is completed. "Returned" is refunded. Nothing else is allowed.)
3. `sales` = add line_total of every `completed` AND every `refunded` order.
   Cancelled orders are never counted.
4. `refunds` = add line_total of the `refunded` orders only.
5. `revenue` = sales - refunds (this equals the sum of the completed orders).
6. Expense ledger: put each line in one category by its memo/type words:
   - `product_cost`: Inventory, Wholesale, Cost of goods, Supplier invoice
   - `shipping`: Postage, Freight, Carrier, Shipping labels
   - `platform_fees`: Marketplace fee, Payment processing, Listing fee, Transaction fee
   - `advertising`: Ads, Sponsored, Promotion, Advertising
   - `other`: Software, Subscription, Office supplies, anything else
   Add the amounts per category. A credit (`-5.00` or `(5.00)`) is negative:
   subtract it. A category with no lines is 0.
7. `total_expenses` = sum of the five categories.
8. `net_profit` = revenue - total_expenses. It can be negative (use a minus sign).
9. Remove thousands separators keeping every digit: `1,234.50` -> `1234.50`,
   `12,000` -> `12000`, `233,000` -> `233000` (each comma = three more digits).
10. Work slowly: do each line_total first, then the sums, then re-add once.
    Check: revenue = sales - refunds; net_profit = revenue - total_expenses.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not drop cancelled orders from `orders`; just leave them out of sales.
- Do not subtract refunds from sales twice; refunded orders ARE in sales, then
  subtracted once in refunds.
- Do not use the item name or SKU as order_id.
- Do not treat a discount as a percent; it is dollars off the line.
- Do not use any status or category word that is not in the lists above.
- Do not add a `$` sign or a comma inside numbers.

## Example

Input:
Harbor Supply Co - Monthly report
ORDERS
order_id | item | qty | unit price | discount | status
A-1001 | Canvas Tote | 3 | $12.50 | | Shipped
A-1002 | Steel Bottle | 2 | $18.00 | $4.00 | Refunded
A-1003 | Desk Lamp | 1 | $45.00 | | Cancelled
A-1004 | Candle Set | 4 | $9.75 | $2.50 | Delivered
LEDGER
Wholesale restock | 40.00
Postage | 12.40
Marketplace fee | 8.30
Sponsored listing | 15.00
Carrier credit | (2.40)

Work: A-1001 3x12.50=37.50. A-1002 2x18=36-4=32.00. A-1003 45.00.
A-1004 4x9.75=39-2.5=36.50. sales=37.5+32+36.5=106.00. refunds=32.00.
revenue=74.00. shipping=12.40-2.40=10.00. total_expenses=40+10+8.3+15=73.30.
net_profit=74-73.30=0.70.

Output:
{"store": "Harbor Supply Co", "orders": [{"order_id": "A-1001", "status": "completed", "line_total": 37.5}, {"order_id": "A-1002", "status": "refunded", "line_total": 32.0}, {"order_id": "A-1003", "status": "cancelled", "line_total": 45.0}, {"order_id": "A-1004", "status": "completed", "line_total": 36.5}], "sales": 106.0, "refunds": 32.0, "revenue": 74.0, "expenses": {"product_cost": 40.0, "shipping": 10.0, "platform_fees": 8.3, "advertising": 15.0, "other": 0.0}, "total_expenses": 73.3, "net_profit": 0.7}

### Separator example
Order line `JL-20931 | Oak Cutting Board | 25 | 1,048.99 | 60.00 | Paid`:
unit price 1048.99, line_total = 25 x 1048.99 - 60 = 26224.75 - 60 = 26164.75, status completed.
