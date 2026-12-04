---
name: s0126
description: Confirm an institution's assets and liabilities from a balance sheet, income and expense schedule, and loan documentation register.
---

# Financial Examination Confirmation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"institution": "...", "assets_equal_liabilities_plus_equity": true, "net_operating_income": 0, "loans_documented": 0, "loans_missing_documentation": 0, "documentation_status": "complete"}

No markdown fences. No extra prose.

## Steps

1. Find the institution name in the packet header. Copy it exactly, with its original capitalization and all words.
2. Find Total assets, Total liabilities and Total equity on the balance sheet. Remove thousands separators but keep every digit: 233,000 becomes 233000.
3. Set assets_equal_liabilities_plus_equity to true only when total assets equals total liabilities plus total equity exactly. Otherwise set it to false.
4. Find operating income and operating expenses on the income and expense schedule. net_operating_income = operating income minus operating expenses.
5. Count loan files in the loan documentation register. Count the ones marked complete as loans_documented, and the ones marked incomplete or missing as loans_missing_documentation.
6. Read the register footer. Set documentation_status to complete only if the footer says all files are complete; otherwise set it to incomplete.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop digits when removing commas. Count the digit groups: each comma stands for three more digits.
- Do not change the institution name's capitalization.
- Do not treat "within" tolerances as equality: assets must equal liabilities plus equity exactly.
- Do not invent fields not listed in the output format.

## Examples

### Example 1
Input: Harbor Supply Co balance sheet: Total assets 1,250,000; Total liabilities 1,000,000; Total equity 250,000. Operating income 90,000; operating expenses 50,000. Register: 12 files, all complete. Footer: all files complete.
Output:
{"institution": "Harbor Supply Co", "assets_equal_liabilities_plus_equity": true, "net_operating_income": 40000, "loans_documented": 12, "loans_missing_documentation": 0, "documentation_status": "complete"}

### Example 2
Input: Quillon Trust balance sheet: Total assets 500,000; Total liabilities 420,000; Total equity 70,000. Operating income 60,000; operating expenses 75,000. Register: 9 files, 7 complete, 2 incomplete. Footer: 2 files outstanding.
Output:
{"institution": "Quillon Trust", "assets_equal_liabilities_plus_equity": false, "net_operating_income": -15000, "loans_documented": 7, "loans_missing_documentation": 2, "documentation_status": "incomplete"}
