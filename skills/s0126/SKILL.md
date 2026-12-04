---
name: s0126
description: Review a financial-institution statement packet and confirm assets, liabilities, net operating income and loan documentation.
---

# Financial Examination Review (Project 90)

You are given a statement packet. Confirm the institution's assets and liabilities against the line items, compute net operating income, and count documented loans.

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"institution": "...", "total_assets": 0, "total_liabilities": 0, "net_operating_income": 0, "loans_documented": 0, "loans_total": 0, "assets_match": "match", "liabilities_match": "match"}

## Steps

1. Copy the institution name exactly as printed, character for character, with its original capitalization and suffix.
2. Sum every asset line amount to get total_assets. Sum every liability line amount to get total_liabilities.
3. Remove thousands separators when reading amounts: `233,000` becomes `233000`. Keep every digit. Count digit groups: each comma stands for three more digits.
4. net_operating_income is the sum of all income and expense lines, with expenses already negative.
5. loans_total is the number of loan rows. loans_documented is the number of rows marked documented yes.
6. assets_match is "match" only when total_assets equals the reported total assets figure exactly; otherwise "mismatch". Same rule for liabilities_match against reported total liabilities.
7. Check every field before answering: integers are whole numbers, match values are exactly "match" or "mismatch".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not lowercase or shorten the institution name.
- Do not drop digits when removing commas.
- Do not treat a "within" or near-equal total as a match; match means exactly equal.
- Do not put expenses as positive numbers in net operating income.
- Do not count loans marked missing or not documented as documented.

## Examples

### Example 1
Input: Harbor Savings Bank. Assets: Cash 120,000; Loans receivable 880,000. Reported total assets 1,000,000. Liabilities: Deposits 900,000. Reported total liabilities 900,000. Income: Interest income 50,000; Operating expense -30,000. Loans: LN-101 documented; LN-102 missing.
Output:
{"institution": "Harbor Savings Bank", "total_assets": 1000000, "total_liabilities": 900000, "net_operating_income": 20000, "loans_documented": 1, "loans_total": 2, "assets_match": "match", "liabilities_match": "match"}

### Example 2
Input: Quillon Credit Union. Assets: Cash 45,500; Securities 254,500. Reported total assets 290,000. Liabilities: Member shares 240,000; Payables 10,000. Reported total liabilities 240,000. Income: Loan interest 33,000; Fee income 7,000; Operating expense -15,000. Loans: LN-7 file complete; LN-8 file incomplete; LN-9 documented.
Output:
{"institution": "Quillon Credit Union", "total_assets": 300000, "total_liabilities": 250000, "net_operating_income": 25000, "loans_documented": 2, "loans_total": 3, "assets_match": "mismatch", "liabilities_match": "mismatch"}
