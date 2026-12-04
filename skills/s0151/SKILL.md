---
name: s0151
description: Turn an online store's order export and expense register into revenue, sales, expense and profit figures as one JSON object.
---

# Online Store Revenue, Sales and Expenses (Project 90, <= 3B Tier)

You get an order export (qty, unit price, discount, status), a payment-processor
fee rate, and an expense register. Output ONE JSON object. No prose, no ``` fences.

## Output Format

{"orders": [{"order_id": "...", "status": "...", "line_total": 0.00}],
 "gross_sales": 0.00, "refunds": 0.00, "net_revenue": 0.00,
 "expenses_by_category": [{"category": "inventory", "total": 0.00},
   {"category": "shipping", "total": 0.00}, {"category": "advertising", "total": 0.00},
   {"category": "software", "total": 0.00}, {"category": "platform_fees", "total": 0.00},
   {"category": "payment_processing", "total": 0.00}, {"category": "other", "total": 0.00}],
 "total_expenses": 0.00, "net_profit": 0.00}

All money values are plain JSON numbers: no $ sign, no commas.
`1,250.00` becomes `1250.00` (keep every digit: `233,000` becomes `233000`).

## Steps

1. Orders. Write one entry per order line, in the same order as the input.
   - `order_id`: copy character for character (capitals, dash, digits), e.g. `HS-1041`.
   - `status`: one of `shipped`, `refunded`, `cancelled`.
     - shipped = delivered/fulfilled/completed order.
     - refunded = returned or money paid back. It WAS a sale first.
     - cancelled = canceled or voided. Never a sale.
   - `line_total` = quantity x unit price x (100 - discount%) / 100,
     rounded to 2 decimals (the third decimal 5 or more rounds up).
     Do this for EVERY line, cancelled ones too.
2. `gross_sales` = add line totals of orders whose status is `shipped` OR `refunded`.
   (Refunded lines ARE in gross sales. Cancelled lines are NOT.)
3. `refunds` = add line totals of `refunded` orders only.
4. `net_revenue` = gross_sales - refunds.
5. Expenses. Put every register row into one category using the row's own
   category word, else these cues:
   - inventory: wholesale stock, product purchase, supplier invoice
   - shipping: postage, shipping labels, courier, packaging
   - advertising: ads, ad spend, marketing
   - software: software, app subscription, accounting tool, plugin
   - platform_fees: platform fee, marketplace fee, listing fee, commission, store plan
   - other: anything else
   Add the rows of each category. A category with no rows gets 0.
6. `payment_processing` is NOT in the register. It = gross_sales x fee% / 100,
   rounded to 2 decimals. (Fee is charged on gross sales, refunds are not given back.)
7. Keep the seven categories in the exact order shown above.
8. `total_expenses` = add all seven category totals (including payment_processing).
9. `net_profit` = net_revenue - total_expenses. A loss is a negative number.
10. Re-check: gross_sales - refunds = net_revenue; seven totals add to
    total_expenses; net_revenue - total_expenses = net_profit.

## Traps (Do Not Do These)

- Do not count cancelled orders in gross_sales.
- Do not drop refunded orders from gross_sales; subtract them through `refunds`.
- Do not forget the discount; 10% off means multiply by 0.90.
- Do not use quantity x price without rounding to cents.
- Do not reorder, skip or add order lines or categories.
- Do not change the case of order ids.
- Do not wrap the answer in ``` fences or add text before or after the JSON.

## Example

Input:
Harbor Supply Co - order export, March
Order | Qty | Unit price | Discount | Status
HS-1041 | 2 | $24.50 | 10% | shipped
HS-1042 | 1 | $80.00 | 0% | refunded
HS-1043 | 3 | $12.00 | 0% | cancelled
HS-1044 | 4 | $9.99 | 5% | shipped
Payment processor fee: 3% of gross sales.
Expense register
Meta ads | $120.00
USPS shipping labels | $64.30
Wholesale stock, supplier invoice | $310.00
Store plan (platform fee) | $39.00

Work:
- HS-1041: 2 x 24.50 = 49.00; x 0.90 = 44.10
- HS-1042: 80.00. HS-1043: 36.00 (cancelled, ignored in sums).
- HS-1044: 4 x 9.99 = 39.96; x 0.95 = 37.962, rounds to 37.96
- gross_sales = 44.10 + 80.00 + 37.96 = 162.06; refunds = 80.00; net_revenue = 82.06
- fee = 162.06 x 3 / 100 = 4.8618, rounds to 4.86
- total_expenses = 310.00 + 64.30 + 120.00 + 39.00 + 4.86 = 538.16
- net_profit = 82.06 - 538.16 = -456.10

Output:
{"orders": [{"order_id": "HS-1041", "status": "shipped", "line_total": 44.10},
{"order_id": "HS-1042", "status": "refunded", "line_total": 80.00},
{"order_id": "HS-1043", "status": "cancelled", "line_total": 36.00},
{"order_id": "HS-1044", "status": "shipped", "line_total": 37.96}],
"gross_sales": 162.06, "refunds": 80.00, "net_revenue": 82.06,
"expenses_by_category": [{"category": "inventory", "total": 310.00},
{"category": "shipping", "total": 64.30}, {"category": "advertising", "total": 120.00},
{"category": "software", "total": 0.00}, {"category": "platform_fees", "total": 39.00},
{"category": "payment_processing", "total": 4.86}, {"category": "other", "total": 0.00}],
"total_expenses": 538.16, "net_profit": -456.10}
