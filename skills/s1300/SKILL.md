---
name: s1300
description: Verify income eligibility of weatherization program participants by comparing gross annual income to the program limit for the household size.
---

# Verify Income Eligibility (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text:

{"applicant_name": "<name>", "household_size": <integer>, "gross_annual_income": <number>, "income_limit": <number>, "verified_income_eligible": <true|false>, "eligibility_status": "<eligible|not_eligible>"}

No markdown fences. No commentary.

## Steps

1. Copy the applicant name exactly as written, with its original capitalization.
2. Read the household size as an integer.
3. Read the gross annual income as a number. Remove thousands separators and keep every digit: 41,250 becomes 41250.
4. Read the income limit for that household size as a number, the same way.
5. Set verified_income_eligible to true only if gross_annual_income is less than or equal to income_limit. Set it to false if gross_annual_income is greater than income_limit.
6. Set eligibility_status to "eligible" when verified_income_eligible is true, otherwise "not_eligible".
7. Check the output: keys in the order above, numbers without commas, booleans as true or false.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the applicant name.
- Do not drop digits when removing commas: 233,000 is 233000.
- Do not treat income equal to the limit as not eligible; equal means eligible.
- Do not use the limit for a different household size.

## Examples

### Example 1
Input: Applicant Maria Lindqvist, household of 3, gross annual income $41,250, program limit for 3 persons $52,000.
Output:
{"applicant_name": "Maria Lindqvist", "household_size": 3, "gross_annual_income": 41250, "income_limit": 52000, "verified_income_eligible": true, "eligibility_status": "eligible"}

### Example 2
Input: Applicant Tomas Okafor, household of 2, gross annual income $38,900, program limit for 2 persons $35,000.
Output:
{"applicant_name": "Tomas Okafor", "household_size": 2, "gross_annual_income": 38900, "income_limit": 35000, "verified_income_eligible": false, "eligibility_status": "not_eligible"}
