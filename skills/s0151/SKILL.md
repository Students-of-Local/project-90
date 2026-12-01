---
name: s0151
description: Compute gross sales, refunds, net revenue, and total expenses for an online merchant from listed order lines, refunds, and expenses.
---

# Online Merchant Revenue, Sales and Expenses (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these four keys, numbers only, no fences, no prose:

{"gross_sales": 0.0, "refunds": 0.0, "net_revenue": 0.0, "total_expenses": 0.0}

## Steps

1. Find every order line. Each line is a unit price and a quantity.
2. For each line, multiply unit price by quantity. Add all products. This is gross_sales.
3. Find every refund amount. Add them. This is refunds.
4. net_revenue = gross_sales minus refunds.
5. Find every expense amount. Add them. This is total_expenses.
6. Round each value to 2 decimal places.
7. Write the JSON object. Use numbers, not strings.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not put numbers in quotes.
- Do not subtract expenses from revenue; report them separately.
- Do not add refunds to gross_sales.

## Examples

### Example 1
Input: Lines: 2 units at 10.00 and 1 unit at 5.50. Refund of 3.00. Expenses of 4.00 and 1.25.
Output:
{"gross_sales": 25.5, "refunds": 3.0, "net_revenue": 22.5, "total_expenses": 5.25}
