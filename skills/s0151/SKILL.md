---
name: s0151
description: Turn an online store's order export and expense ledger into revenue, sales, expense and profit figures as one JSON object.
---

# Online Store Revenue, Sales and Expenses (Project 90, <= 3B Tier)

You get a sales export (one line per order), an expense ledger, and a marketplace fee rate.
You answer with ONE JSON object. No prose, no markdown fences.

## Output Format (exact keys, exact order)

{"store":"<name>","gross_sales":0.00,"refunds":0.00,"net_sales":0.00,"shipping_revenue":0.00,"total_revenue":0.00,"expenses":{"cost_of_goods":0.00,"shipping_postage":0.00,"platform_fees":0.00,"advertising":0.00,"software":0.00,"other":0.00},"total_expenses":0.00,"net_profit":0.00}

All money values are plain JSON numbers with 2 decimals: no $ sign, no commas, no quotes.
Keep every digit: 12,340.50 becomes 12340.50 (each comma stood for three more digits).
`store` is copied character for character, with the same capital letters (example: Harbor Supply Co).

## Status words (order lines)

- shipped = the words Shipped or Delivered. The sale counts and its shipping fee counts.
- refunded = the words Refunded or Returned. The sale is counted in gross_sales and then taken back in refunds. Its shipping fee does NOT count.
- cancelled = the words Cancelled or Canceled. Ignore the whole line everywhere. Nothing counts.

## Expense words (ledger lines)

- cost_of_goods: COGS, Inventory purchase, Wholesale stock
- shipping_postage: Postage, Shipping labels, Carrier charges
- advertising: Ads, Advertising, Social promo
- software: Software, Subscription, Accounting app
- other: Packaging, Office supplies, Misc (also anything that fits no other word)

The platform_fees ledger value is NOT in the ledger. You compute it (step 6).

## Steps

1. Write the store name exactly as printed in the header.
2. For each order line that is not cancelled: line total = units x unit price - discount.
3. gross_sales = add the line totals of all shipped and refunded orders.
   refunds = add the line totals of refunded orders only.
   net_sales = gross_sales - refunds.
4. shipping_revenue = add the shipping fees of shipped orders only (a fee of 0.00 adds nothing).
5. total_revenue = net_sales + shipping_revenue.
6. platform_fees = net_sales x fee percent / 100. Round half up to cents (4.745 becomes 4.75).
7. Add the ledger amounts for each of the five other categories. A category with no lines is 0.00.
8. total_expenses = add all six expense values (the five sums and platform_fees).
9. net_profit = total_revenue - total_expenses. If it is below zero, write a minus sign (-6.84).
10. Re-check: net_sales + refunds = gross_sales; the six expenses add up to total_expenses. Then print the JSON only.

## Traps (Do Not Do These)

- Do not count cancelled orders anywhere.
- Do not count shipping of refunded orders in shipping_revenue.
- Do not add shipping_revenue into net_sales or gross_sales. It only goes into total_revenue.
- Do not subtract the refund twice: refunds is the line total of the refunded order, not more.
- Do not subtract the discount again after computing the line total.
- Do not put the fee percent into the ledger sums; platform_fees comes only from net_sales.
- Do not add extra keys, notes or ``` fences.

## Example 1

Input:
Harbor Supply Co - Monthly Sales Export
Order | Status | Qty | Unit price | Discount | Shipping charged
A-1001 | Shipped | 2 | 18.50 | 0.00 | 4.99
A-1002 | Refunded | 1 | 42.00 | 5.00 | 6.50
A-1003 | Cancelled | 3 | 12.00 | 0.00 | 5.00
A-1004 | Delivered | 4 | 9.75 | 3.00 | 0.00
Expense ledger
Dockside Wholesale | Inventory purchase | 30.00
Dockside Wholesale | COGS | 10.00
QuickPost | Postage | 8.40
AdBeam | Ads | 12.00
LedgerLite | Accounting app | 9.00
BoxMart | Packaging | 3.60
Marketplace fee: 6.5% of net sales

Work: lines A-1001 = 37.00, A-1002 = 42.00 - 5.00 = 37.00, A-1004 = 39.00 - 3.00 = 36.00 (A-1003 ignored).
gross 110.00, refunds 37.00, net 73.00. Shipping: 4.99 + 0.00 = 4.99. Revenue 77.99.
Fee 73.00 x 6.5% = 4.745 -> 4.75. Expenses: 40.00, 8.40, 4.75, 12.00, 9.00, 3.60 = 77.75. Profit 0.24.

Output:
{"store":"Harbor Supply Co","gross_sales":110.00,"refunds":37.00,"net_sales":73.00,"shipping_revenue":4.99,"total_revenue":77.99,"expenses":{"cost_of_goods":40.00,"shipping_postage":8.40,"platform_fees":4.75,"advertising":12.00,"software":9.00,"other":3.60},"total_expenses":77.75,"net_profit":0.24}

## Example 2 (different wording, loss)

Input:
Juniper Lane Books - orders
B-77 Delivered 3 x 15.00, discount 0.00, shipping 5.50
B-78 Delivered 1 x 60.00, discount 10.00, shipping 0.00
B-79 Returned 2 x 20.00, discount 0.00, shipping 4.00
Paid out: Page Turner Distributors, Wholesale stock, 52.25; FleetParcel, Carrier charges, 11.10;
ShoutOut, Social promo, 15.00; CartCloud, Subscription, 14.99; Penny Office, Office supplies, 6.40
Platform fee 8 percent of net sales.

Work: 45.00, 50.00, 40.00. gross 135.00, refunds 40.00, net 95.00. Shipping 5.50 + 0.00 = 5.50. Revenue 100.50.
Fee 95.00 x 8% = 7.60. Expenses 52.25 + 11.10 + 7.60 + 15.00 + 14.99 + 6.40 = 107.34. Profit 100.50 - 107.34 = -6.84.

Output:
{"store":"Juniper Lane Books","gross_sales":135.00,"refunds":40.00,"net_sales":95.00,"shipping_revenue":5.50,"total_revenue":100.50,"expenses":{"cost_of_goods":52.25,"shipping_postage":11.10,"platform_fees":7.60,"advertising":15.00,"software":14.99,"other":6.40},"total_expenses":107.34,"net_profit":-6.84}
