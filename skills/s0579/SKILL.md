---
name: s0579
description: Decide whether a client qualifies for financial assistance from household income against a program limit, and report the margin.
---

# Determine Client Financial Assistance Eligibility (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with exactly these keys, no fences, no prose:

{"eligible": <true|false>, "monthly_income": <number>, "income_limit": <number>, "margin": <number>}

## Steps

1. Read the monthly gross household income and the monthly income limit from the input.
2. Copy monthly_income and income_limit exactly as stated (numbers only).
3. Compute margin = income_limit minus monthly_income (keep the sign).
4. Set eligible to true only if monthly_income is less than or equal to income_limit; otherwise false.
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not use household size to change the limit; the input already gives the limit.
- Do not write "true" or "false" in quotes; use JSON booleans.
- Do not round the margin.

## Examples

### Example 1
Input: Household of 3, gross monthly income $2450.00, program limit $2800.00.
Output:
{"eligible": true, "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 350.0}

### Example 2
Input: Household of 1, gross monthly income $1900.50, program limit $1500.00.
Output:
{"eligible": false, "monthly_income": 1900.5, "income_limit": 1500.0, "margin": -400.5}
