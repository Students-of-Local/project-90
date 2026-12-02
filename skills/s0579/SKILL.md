---
name: s0579
description: Determine whether a client is eligible for financial assistance by comparing monthly gross household income to the program income limit.
---

# Determine Client Eligibility for Financial Assistance (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"eligible": true or false, "monthly_income": number, "income_limit": number, "reason": "income_at_or_below_limit" or "income_above_limit"}

No markdown fences. No extra keys. No prose.

## Steps

1. Find the monthly gross household income in the input. Use that number as monthly_income.
2. Find the income limit for the household size in the input. Use that number as income_limit.
3. If monthly_income is less than or equal to income_limit, set eligible to true and reason to "income_at_or_below_limit".
4. If monthly_income is greater than income_limit, set eligible to false and reason to "income_above_limit".
5. Copy both numbers exactly as written in the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not compare against the wrong household size.
- Do not treat equal income as ineligible; equal means eligible.
- Do not add keys that are not in the output format.

## Examples

### Example 1
Input:
Household size: 3. Monthly gross income: 2450 dollars. Program income limit for 3 persons: 2600 dollars.
Output:
{"eligible": true, "monthly_income": 2450, "income_limit": 2600, "reason": "income_at_or_below_limit"}

### Example 2
Input:
Household size: 2. Monthly gross income: 2100 dollars. Program income limit for 2 persons: 1900 dollars.
Output:
{"eligible": false, "monthly_income": 2100, "income_limit": 1900, "reason": "income_above_limit"}
