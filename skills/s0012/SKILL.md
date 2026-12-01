---
name: s0012
description: Check each food service expenditure for authorization and budget compliance, returning structured JSON.
---

# Food Service Budget and Transaction Review (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object. No markdown fences, no prose.

{"transactions": [{"id": "<id>", "category": "<category>", "amount": <number>, "authorized": <true|false>, "within_budget": <true|false>}], "total_over_budget": <number>}

## Steps

1. Read the budget limit and the list of transactions.
2. For each transaction, copy its id, category and amount exactly.
3. Set authorized to true only if the transaction says "authorized" and not "not authorized". Otherwise false.
4. Set within_budget to true if the running total of amounts up to and including this transaction is less than or equal to the budget limit, else false.
5. total_over_budget is the amount by which the sum of all transaction amounts exceeds the budget limit, or 0 if it does not.
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent transactions or change amounts.
- Do not write authorized as a string.
- Do not use negative values for total_over_budget.

## Examples

### Example 1
Input: Budget limit 5000. T1 supplies 1200 authorized. T2 equipment 800 not authorized.
Output:
{"transactions": [{"id": "T1", "category": "supplies", "amount": 1200, "authorized": true, "within_budget": true}, {"id": "T2", "category": "equipment", "amount": 800, "authorized": false, "within_budget": true}], "total_over_budget": 0}
