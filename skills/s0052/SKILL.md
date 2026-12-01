---
name: s0052
description: Summarize a clinical research budget into total planned, total disbursed, remaining balance, and percent used.
---

# Clinical Research Budget Summary (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, no markdown fences, no prose:

{"currency": "<CODE>", "total_planned": <number>, "total_disbursed": <number>, "remaining_balance": <number>, "percent_used": <number>}

## Steps

1. Read the currency code stated in the budget (USD, EUR, or GBP).
2. List every line item with its planned amount and disbursed amount.
3. total_planned = sum of all planned amounts.
4. total_disbursed = sum of all disbursed amounts.
5. remaining_balance = total_planned - total_disbursed.
6. percent_used = total_disbursed / total_planned * 100, rounded to 2 decimal places.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the output format.
- Do not put numbers in quotes.
- Do not invent line items or amounts not in the input.

## Examples

### Example 1
Input:
Currency: USD
Line items: rent planned 1000 disbursed 400; supplies planned 2500 disbursed 1250.
Output:
{"currency": "USD", "total_planned": 3500, "total_disbursed": 1650, "remaining_balance": 1850, "percent_used": 47.14}
