---
name: s0012
description: Check each food service expenditure for authorization and budget compliance, returning structured JSON.
---

# Food Service Budget and Transaction Review

You only extract fields. A script computes within_budget and total_over_budget, so do NOT compute them.

## Output Format

Return only one JSON object, no prose. Put each transaction on ONE line. Fields:

{"budget_limit": <number>,
 "transactions": [
 {"id": "<id>", "category": "<category>", "amount": <number>, "authorized": <true|false>}
]}

## Steps

1. Copy the budget limit as a number into budget_limit.
2. List every transaction exactly once, in the order given. Do not repeat or invent any.
3. id: copy it exactly (e.g. TX12).
4. amount: copy the number exactly.
5. category must be one of payroll, supplies, equipment, utilities, other. Map the words:
   - payroll, wages -> payroll
   - supplies, food stock -> supplies
   - equipment -> equipment
   - utilities -> utilities
   - miscellaneous, other -> other
   ("food stock" is supplies, never equipment.)
6. authorized: true only if the text says "authorized". "not authorized" or "unauthorized" -> false. Use real booleans, not strings.
7. Do not add within_budget or total_over_budget.

## Example

Input: Food service budget limit 5000 for the period. Transaction T1: food stock expense of 1200, authorized. Transaction T2: wages expense of 800, not authorized.

Output:
{"budget_limit": 5000, "transactions": [
{"id": "T1", "category": "supplies", "amount": 1200, "authorized": true},
{"id": "T2", "category": "payroll", "amount": 800, "authorized": false}
]}

If you get a FIX message, correct the reply and output the whole JSON object again.
