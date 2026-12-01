---
name: s0151
description: Compute revenue, gross sales, refunds and total expenses for an online merchant from a stated list of sales lines, refunds and expenses.
---

# Online Merchant Revenue and Expenses (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, in this order:

{"merchant": "<name>", "gross_sales": <number>, "refunds": <number>, "net_revenue": <number>, "total_expenses": <number>}

No markdown fences. No prose.

## Steps

1. Copy the merchant name exactly as written.
2. Gross sales = sum of quantity * unit_price over every sales line.
3. Refunds = the refunded amount as stated.
4. Net revenue = gross sales minus refunds.
5. Total expenses = sum of every expense amount.
6. Write numbers with two decimal places, no currency symbols, no thousands separators.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed.
- Do not subtract expenses from revenue; report them separately.
- Do not round intermediate values.

## Examples

### Example 1
Input: Merchant Harbor Lane Goods sold 3 units at 20.00 and 2 units at 15.50. Refunds 10.00. Expenses 5.00 and 7.25.
Output:
{"merchant": "Harbor Lane Goods", "gross_sales": 91.00, "refunds": 10.00, "net_revenue": 81.00, "total_expenses": 12.25}
