---
name: s0151
description: Turn an online store's order list and expense list into gross sales, refunds, net revenue, expenses by category, total expenses and net profit as one JSON object.
---

# Online Store Revenue, Sales and Expenses (Project 90, <= 3B Tier)

You get a store ledger: a header (store name, period), order lines, expense lines and a card processing fee rate. You output ONE JSON object with the totals. No prose, no ``` fences.

## Output Format

Exactly these keys, in this order:

{"store_name": "<copy>", "period": "<copy>", "gross_sales": 0.00, "refunds": 0.00, "net_revenue": 0.00, "expenses": {"cost_of_goods": 0.00, "shipping": 0.00, "advertising": 0.00, "software": 0.00, "other": 0.00, "processing_fees": 0.00, "total": 0.00}, "net_profit": 0.00}

All money values are plain JSON numbers with 2 decimals: no dollar sign, no commas.

## Steps

1. Copy store_name and period character for character (keep capital letters, e.g. `Harbor Supply Co`).
2. Remove thousands commas from every number, keeping every digit: `1,250.00` becomes `1250.00`, `12,400` becomes `12400`. Each comma stands for three more digits.
3. For every order line compute line total = quantity x unit price. Write each one down.
4. Sort the order lines by status:
   - shipped (also delivered, fulfilled): a sale.
   - refunded (also returned): a sale AND a refund. It counts in gross sales and again in refunds.
   - cancelled (also canceled, voided): NOT a sale. Ignore it completely.
5. gross_sales = sum of line totals of shipped + refunded lines.
6. refunds = sum of line totals of refunded lines only.
7. net_revenue = gross_sales - refunds.
8. Put each expense line into one category and add up each category:
   - cost_of_goods: wholesale, inventory, supplier, COGS
   - shipping: postage, labels, freight
   - advertising: ads, promotion
   - software: subscription, platform fee, apps
   - other: everything else (supplies, office)
   Use the category written on the line when there is one. A category with no lines is 0.00.
9. processing_fees = gross_sales x rate / 100, rounded to cents (half cent rounds up). The rate is the `N%` in the ledger. Use gross_sales (step 5), NOT net_revenue. The fee is not in the expense list; you add it yourself.
10. expenses.total = cost_of_goods + shipping + advertising + software + other + processing_fees.
11. net_profit = net_revenue - expenses.total. If expenses are larger the result is negative: write a minus sign.
12. Check before answering: net_revenue = gross_sales - refunds; total = sum of the six; net_profit = net_revenue - total.

## Traps (Do Not Do These)

- Do not count cancelled orders as sales.
- Do not drop a refunded order from gross_sales; it is subtracted only through refunds.
- Do not take the fee from net_revenue.
- Do not forget the processing fee in expenses.total.
- Do not add the unit price alone; multiply by quantity first.
- Do not wrap output in ``` fences or add any extra key or text.
- Do not put a dollar sign or comma inside a number.

## Worked Example

Input:
Harbor Supply Co - March 2025 ledger
Orders:
HS-1001 | 2 x 15.00 | shipped
HS-1002 | 1 x 40.00 | refunded
HS-1003 | 3 x 10.00 | cancelled
HS-1004 | 4 x 7.25 | shipped
Expenses:
Wholesale restock | 38.50 | cost of goods
Postage labels | 12.00 | shipping
Facebook ads | 20.00 | advertising
Shop platform subscription | 29.00 | software
Packing tape | 6.50 | other
Card processing fee rate: 3%

Work:
- Line totals: 30.00, 40.00, 30.00 (cancelled, ignored), 29.00.
- gross_sales = 30.00 + 40.00 + 29.00 = 99.00
- refunds = 40.00
- net_revenue = 99.00 - 40.00 = 59.00
- processing_fees = 99.00 x 3 / 100 = 2.97
- total = 38.50 + 12.00 + 20.00 + 29.00 + 6.50 + 2.97 = 108.97
- net_profit = 59.00 - 108.97 = -49.97

Output:
{"store_name": "Harbor Supply Co", "period": "March 2025", "gross_sales": 99.00, "refunds": 40.00, "net_revenue": 59.00, "expenses": {"cost_of_goods": 38.50, "shipping": 12.00, "advertising": 20.00, "software": 29.00, "other": 6.50, "processing_fees": 2.97, "total": 108.97}, "net_profit": -49.97}

## Second Example (commas, no refund)

Input:
Juniper Lane Goods, Q2 2025
 JL-220 | qty 12 | $18.99 | delivered
 JL-221 | qty 3 | $1,125.50 | shipped
 Supplier invoice 8841 | $1,432.17 | wholesale
 Search ads | $350.00 | ads
 Fee rate 2.9%

Work: lines 227.88 and 3376.50. gross_sales = 3604.38, refunds = 0.00, net_revenue = 3604.38. Fee = 3604.38 x 2.9 / 100 = 104.53 (104.5270 rounds to 104.53). Total = 1432.17 + 350.00 + 104.53 = 1886.70. net_profit = 3604.38 - 1886.70 = 1717.68.

Output:
{"store_name": "Juniper Lane Goods", "period": "Q2 2025", "gross_sales": 3604.38, "refunds": 0.00, "net_revenue": 3604.38, "expenses": {"cost_of_goods": 1432.17, "shipping": 0.00, "advertising": 350.00, "software": 0.00, "other": 0.00, "processing_fees": 104.53, "total": 1886.70}, "net_profit": 1717.68}
