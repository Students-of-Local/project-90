---
name: s0579
description: Determine whether a client is eligible for financial assistance by comparing monthly gross household income to the program income limit.
---

# Client eligibility for financial assistance

A script (render.py) does the comparison. Your job is only to copy the two numbers correctly and fill the four keys.

## Output Format

Reply with one JSON object, exactly these keys, nothing else:

{"eligible": true or false, "monthly_income": number, "income_limit": number, "reason": "income_at_or_below_limit" or "income_above_limit"}

No prose. Numbers are plain JSON numbers (no $ sign, no commas, no quotes).

## Steps

1. monthly_income = the monthly gross household income in the input. If several income sources are listed for the month, add them up.
2. income_limit = the limit that belongs to the client's household size. If the input lists limits for several sizes, pick the one that matches the household size; ignore the others.
3. If monthly_income <= income_limit: eligible true, reason "income_at_or_below_limit". Otherwise: eligible false, reason "income_above_limit". Equal income is eligible.
4. Output the JSON object.

## Traps

- Do not use a limit for a different household size.
- Do not use household size as a number in the output.
- Do not add keys, fences or text.
- Equal means eligible.

## Examples

Input:
Household size: 3. Monthly gross income: 2450 dollars. Program income limit for 3 persons: 2600 dollars.
Output:
{"eligible": true, "monthly_income": 2450, "income_limit": 2600, "reason": "income_at_or_below_limit"}

Input:
Household size: 2. Limits: 1 person 1500, 2 persons 1900, 3 persons 2300. Monthly gross income: 2100 dollars.
Output:
{"eligible": false, "monthly_income": 2100, "income_limit": 1900, "reason": "income_above_limit"}

## If render.py reports a FIX line

Correct the reply as instructed and answer again with the JSON object only.
