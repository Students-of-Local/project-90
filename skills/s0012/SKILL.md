---
name: s0012
description: Decide whether a food service expenditure is authorized and within budget, and report the remaining budget.
---

# Food Service Budget Authorization Check (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"category": "<authorized_within_budget | authorized_over_budget | unauthorized>", "expenditure": "<name as stated>", "amount": <number>, "remaining_budget": <number>}

No markdown fences. No extra keys. No prose.

## Steps

1. Find the expenditure name, its amount, and the budget remaining before it.
2. Check whether the input says it was authorized or approved. If it says not authorized or no approval, category is "unauthorized".
3. If authorized and amount is less than or equal to the budget remaining, category is "authorized_within_budget".
4. If authorized and amount is greater than the budget remaining, category is "authorized_over_budget".
5. remaining_budget = budget_remaining - amount, rounded to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent fields.
- Do not treat an unauthorized expenditure as within budget.

## Examples

### Example 1
Input: Kitchen knives cost 240.00 dollars, approved by the manager. Budget remaining is 1000.00 dollars.
Output:
{"category": "authorized_within_budget", "expenditure": "kitchen knives", "amount": 240.0, "remaining_budget": 760.0}

### Example 2
Input: Walk-in cooler repair, 500.00 dollars, not authorized. Budget remaining is 800.00 dollars.
Output:
{"category": "unauthorized", "expenditure": "walk-in cooler repair", "amount": 500.0, "remaining_budget": 300.0}
