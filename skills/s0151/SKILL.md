---
name: s0151
description: Calculate revenue, sales, and expenses for an online merchant from a list of records.
---

# Revenue, Sales and Expenses (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these four keys, no fences, no prose:

{"revenue": <number>, "sales_count": <integer>, "expenses": <number>, "net": <number>}

## Steps

1. Read every record. Each record has a type: "sale" or "expense" (and possibly "refund").
2. revenue = sum of amounts of records with type "sale" minus sum of amounts of type "refund".
3. sales_count = number of records with type "sale" (refunds are not counted). Integer.
4. expenses = sum of amounts of records with type "expense".
5. net = revenue - expenses.
6. Write each number with exactly two decimal places, using a dot. Use the amounts exactly as written; do not round intermediate values.
7. Re-add once before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the four listed.
- Do not count refunds or expenses in sales_count.
- Do not treat expenses as negative revenue.
- Do not write numbers with commas as thousands separators.

## Examples

### Example 1
Input:
sale 20.00
sale 15.50
expense 5.25
refund 4.00
Output:
{"revenue": 31.50, "sales_count": 2, "expenses": 5.25, "net": 26.25}

### Example 2
Input:
sale 100.00
expense 30.00
expense 10.00
Output:
{"revenue": 100.00, "sales_count": 1, "expenses": 40.00, "net": 60.00}
