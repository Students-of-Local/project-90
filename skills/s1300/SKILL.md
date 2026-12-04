---
name: s1300
description: Verify income eligibility of a weatherization program participant by comparing annual household income to the program limit for the household size.
---

# Verify Income Eligibility (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, in this order:

{"participant_name": "...", "household_size": 3, "annual_income": 41250, "income_limit": 52000, "percent_of_limit": 79.3, "eligibility": "eligible"}

No markdown fences, no prose before or after.

## Steps

1. Find the participant name. Copy it character for character, keeping the original capitalization of every word (for example `Harbor Supply Co`, `Maren Holloway`).
2. Find the household size: the number of persons in the household. It is an integer.
3. Find the current-year annual gross household income. Remove every thousands separator and keep every digit: `233,000` becomes `233000`. Count the digit groups: each comma stands for three more digits.
4. Find the program income limit for that household size in the limit table.
5. Compute percent_of_limit = annual_income / income_limit * 100, rounded to one decimal place.
6. Set eligibility to `eligible` when annual_income is less than or equal to income_limit. Set it to `ineligible` when annual_income is greater than income_limit. Note: `eligible` is the rule above (income at or below the limit), not the everyday sense of the word.

## Traps (Do Not Do These)

- Do not drop digits when removing commas. `41,250` is `41250`, not `4125`.
- Do not change the capitalization of the participant name.
- Do not write numbers as strings. `household_size` and the money fields are JSON numbers.
- Do not compute percent_of_limit from the wrong limit row; use the row matching the household size.
- Do not use the everyday meaning of a word for the enum; follow the rule in step 6.

## Examples

### Example 1
Input: Intake: Harbor Supply Co wage record for Maren Holloway. Household of 3 persons. Current-year gross income 41,250. Limit table: 1 person 36000, 2 persons 41000, 3 persons 52000.
Output:
{"participant_name": "Maren Holloway", "household_size": 3, "annual_income": 41250, "income_limit": 52000, "percent_of_limit": 79.3, "eligibility": "eligible"}

### Example 2
Input: Client Dorian Vance, household size 2, annual income $44,800. Program limit for 2 persons is 41,000.
Output:
{"participant_name": "Dorian Vance", "household_size": 2, "annual_income": 44800, "income_limit": 41000, "percent_of_limit": 109.3, "eligibility": "ineligible"}
