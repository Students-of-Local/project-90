---
name: s0151
description: Compute an online store's gross sales, net revenue, expenses and net profit from its sales and cost figures and answer as one JSON object.
---

# Online Store Revenue, Sales and Expenses (Project 90, <= 3B Tier)

You act as the spreadsheet. Read the figures, do the arithmetic in order, answer with JSON only.

## Output Format

Exactly one JSON object, these 9 keys, in this order, all plain numbers with at most 2 decimals.
No ``` fences, no text before or after, no $ signs, no commas inside numbers.

{"gross_sales": 0.00, "refunds": 0.00, "net_revenue": 0.00, "cost_of_goods": 0.00, "shipping_cost": 0.00, "advertising_cost": 0.00, "platform_fees": 0.00, "total_expenses": 0.00, "net_profit": 0.00}

## Steps

1. Find these 7 figures in the input: units sold, price per unit, refunds (total dollars),
   item cost per unit, shipping cost (total), advertising cost (total), platform fee percent.
   If refunds are not mentioned, use 0.
2. gross_sales = units sold x price per unit.
3. refunds = the refunds figure, copied.
4. net_revenue = gross_sales - refunds.
5. cost_of_goods = units sold x item cost per unit.
6. shipping_cost and advertising_cost = the figures, copied.
7. platform_fees = fee percent / 100 x net_revenue (NOT of gross_sales). Round to 2 decimals
   (0.005 and above rounds up).
8. total_expenses = cost_of_goods + shipping_cost + advertising_cost + platform_fees.
9. net_profit = net_revenue - total_expenses. If it is below zero, write a negative number (a loss).
10. Recheck every multiplication and every sum, then write the JSON.

## Traps (Do Not Do These)

- Do not take the platform fee from gross_sales; use net_revenue.
- Do not put platform_fees, refunds or net_revenue into cost_of_goods.
- Do not count refunds as an expense; they reduce revenue only.
- Do not write numbers as strings ("12.50") or with $ or commas.
- Do not add keys such as "revenue" or "notes".
- Do not round before the last step except platform_fees.

## Examples

### Example 1
Input:
A shop sold 120 units at $24.50 each. Refunds issued came to $98.00. Each unit costs $9.75 to buy. Shipping paid was $310.40 and advertising was $450.00. The marketplace charges a 2.9% fee on net revenue.

Work:
- gross_sales = 120 x 24.50 = 2940.00
- net_revenue = 2940.00 - 98.00 = 2842.00
- cost_of_goods = 120 x 9.75 = 1170.00
- platform_fees = 0.029 x 2842.00 = 82.418 -> 82.42
- total_expenses = 1170.00 + 310.40 + 450.00 + 82.42 = 2012.82
- net_profit = 2842.00 - 2012.82 = 829.18

Output:
{"gross_sales": 2940.0, "refunds": 98.0, "net_revenue": 2842.0, "cost_of_goods": 1170.0, "shipping_cost": 310.4, "advertising_cost": 450.0, "platform_fees": 82.42, "total_expenses": 2012.82, "net_profit": 829.18}

### Example 2 (a loss, no refunds)
Input:
Sold 10 units at $15.00. No refunds. Item cost $12.00 per unit. Shipping $40.00. Advertising $60.00. Platform fee 5%.

Work: gross 150.00; net_revenue 150.00; cost_of_goods 120.00; fees 7.50; total_expenses 120 + 40 + 60 + 7.50 = 227.50; net_profit 150.00 - 227.50 = -77.50

Output:
{"gross_sales": 150.0, "refunds": 0.0, "net_revenue": 150.0, "cost_of_goods": 120.0, "shipping_cost": 40.0, "advertising_cost": 60.0, "platform_fees": 7.5, "total_expenses": 227.5, "net_profit": -77.5}
