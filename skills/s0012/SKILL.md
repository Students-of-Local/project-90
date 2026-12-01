---
name: s0012
description: Check food-service expenditures for authorization and budget compliance; output a JSON verdict per transaction plus totals.
---

# Budget and Transaction Review (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object and nothing else. No markdown fences, no prose.

{"transactions": [{"id": "<string>", "category": "<string>", "amount": <number>, "authorized": <true|false>, "within_budget": <true|false>}], "budget_total": <number>, "spent_total": <number>, "all_authorized": <true|false>}

## Steps

1. List every transaction from the input, in the order given. Do not skip any.
2. For each transaction copy its id and category exactly as written.
3. amount = the transaction amount as a plain number (no currency sign, no commas).
4. authorized = true only if the input explicitly says the transaction was approved or authorized. Otherwise false.
5. within_budget = true only if the category's spent-to-date plus this amount does not exceed the category budget.
6. budget_total = sum of all category budgets. spent_total = sum of all transaction amounts.
7. all_authorized = true only if every transaction has authorized = true.
8. Round money to 2 decimal places.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat a missing approval as authorized.
- Do not invent transactions, ids, or budget categories.
- Do not write numbers as strings.
- Do not write true/false as "true"/"false".

## Examples

### Example 1
Input:
Budget: produce 500.00; payroll 2000.00.
Transactions: T1 produce 120.50 approved; T2 payroll 2100.00 approved.
Output:
{"transactions": [{"id": "T1", "category": "produce", "amount": 120.5, "authorized": true, "within_budget": true}, {"id": "T2", "category": "payroll", "amount": 2100.0, "authorized": true, "within_budget": false}], "budget_total": 2500.0, "spent_total": 2220.5, "all_authorized": true}
