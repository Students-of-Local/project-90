---
name: s0012
description: Check food service budget and payroll transactions for authorization and budget compliance.
---

# Budget and Transaction Authorization Review (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with this shape. No markdown fences, no extra prose.

{"transactions": [{"id": "<id>", "category": "<category>", "amount": <number>, "authorized": <true|false>, "within_budget": <true|false>}], "total_spent": <number>}

## Steps

1. Read each transaction record in the input.
2. Copy the id exactly as written.
3. Set category to one of: payroll, supplies, equipment, utilities, other.
4. Set amount to the transaction amount as a number.
5. Set authorized to true only if the record says authorized; otherwise false.
6. Set within_budget to true when the running total including this transaction is at or below the budget limit.
7. Set total_spent to the sum of all amounts.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent transactions or fields.
- Do not write authorized as a string.

## Examples

### Example 1
Input: Budget limit 1000. T1 supplies 200 authorized. T2 utilities 150 not authorized.
Output:
{"transactions": [{"id": "T1", "category": "supplies", "amount": 200, "authorized": true, "within_budget": true}, {"id": "T2", "category": "utilities", "amount": 150, "authorized": false, "within_budget": true}], "total_spent": 350}
