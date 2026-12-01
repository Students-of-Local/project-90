---
name: s0052
description: Reconcile a clinical research budget against disbursements, producing totals, remaining balance, and percent used per category.
---

# Clinical Research Budget Reconciliation (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"study": "<study name>", "total_budget": <number>, "total_disbursed": <number>, "remaining": <number>, "categories": [{"category": "<personnel|supplies|travel|overhead>", "budgeted": <number>, "disbursed": <number>, "percent_used": <number>}]}

## Steps

1. Copy the study name exactly as written.
2. For each category, sum its budgeted amount.
3. For each category, sum its disbursement amounts.
4. total_budget = sum of all budgeted amounts.
5. total_disbursed = sum of all disbursements.
6. remaining = total_budget - total_disbursed.
7. percent_used = disbursed / budgeted * 100, rounded to 2 decimals (0 if budgeted is 0).
8. Output categories in the order personnel, supplies, travel, overhead.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the schema.
- Do not write percent as a fraction; use 0-100.
- Do not omit a category that appears in the budget.

## Examples

### Example 1
Input: Study Alpha-12. Budget: personnel 50000, supplies 10000. Disbursements: personnel 20000, supplies 2500.
Output:
{"study": "Study Alpha-12", "total_budget": 60000, "total_disbursed": 22500, "remaining": 37500, "categories": [{"category": "personnel", "budgeted": 50000, "disbursed": 20000, "percent_used": 40.0}, {"category": "supplies", "budgeted": 10000, "disbursed": 2500, "percent_used": 25.0}]}
