---
name: s0126
description: Confirm an institution's assets and liabilities from balance sheet, income and expense, and loan documentation extracts.
---

# Examine Balance Sheet and Loan Documentation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences.

{"institution": "<name>", "total_assets": <int>, "total_liabilities": <int>, "net_interest_income": <int>, "net_income_before_tax": <int>, "balance_sheet_reconciles": "yes" or "no", "loan_review_status": "<status>"}

## Steps

1. Copy the institution name exactly, with its original capitalization (for example `Harbor Savings Bank`).
2. Read every balance sheet line. Remove commas from numbers and keep every digit: `4,200,000` becomes `4200000`.
3. total_assets = cash + loans_net + securities + other_assets.
4. total_liabilities = deposits + borrowings + other_liabilities.
5. net_interest_income = interest_income - interest_expense.
6. net_income_before_tax = net_interest_income + noninterest_income - noninterest_expense.
7. balance_sheet_reconciles is "yes" only when total_assets equals total_liabilities + equity exactly. Otherwise "no".
8. loan_review_status: copy the review status value as written in the loan file (`complete`, `exceptions_noted`, or `incomplete`).
9. Check every integer. No decimals, no quotes around numbers.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the output format.
- Do not drop digits when removing commas: each comma stands for three digits.
- Do not treat "reconciles" as approximate; it must match exactly.
- Do not change the institution name's capitalization.

## Examples

### Example 1
Input: Harbor Savings Bank. Cash 4,200,000; loans net 31,500,000; securities 9,800,000; other assets 1,100,000. Deposits 38,000,000; borrowings 5,000,000; other liabilities 800,000; equity 2,800,000. Interest income 2,100,000; interest expense 760,000; noninterest income 310,000; noninterest expense 1,020,000. Loan file: 42 documented loans, balance 6,150,000, exceptions noted.
Output: {"institution": "Harbor Savings Bank", "total_assets": 46600000, "total_liabilities": 43800000, "net_interest_income": 1340000, "net_income_before_tax": 630000, "balance_sheet_reconciles": "yes", "loan_review_status": "exceptions_noted"}
