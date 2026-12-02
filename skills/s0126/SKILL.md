---
name: s0126
description: Confirm institution total assets and total liabilities from a balance sheet extract and report loan documentation status.
---

# Balance Sheet and Loan Documentation Review (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, no markdown fences, no prose:

{"institution": <string>, "total_assets": <integer>, "total_liabilities": <integer>, "loan_review": [{"loan_id": <string>, "documentation": "complete" or "incomplete"}]}

## Steps

1. Copy the institution name exactly, keeping original capitalization (for example `Harbor Savings Bank`).
2. List every asset line item. Sum their amounts to get total_assets.
3. List every liability line item. Sum their amounts to get total_liabilities.
4. Remove thousands separators (commas) but keep every digit: `850,000` becomes `850000`.
5. For each loan file, copy the loan_id exactly. Set documentation to "complete" only when the file says all documents on file or complete. Otherwise set it to "incomplete" (for example when it says missing or incomplete).
6. Keep loan_review in input order, one entry per loan file.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or loan ids.
- Do not drop digits when removing commas.
- Do not add fields beyond the four keys.

## Examples

### Example 1
Input:
Institution: Harbor Savings Bank
Assets: Cash and due from banks 120,000; Loans receivable 850,000
Liabilities: Deposits 900,000; Borrowings 40,000
Loan LN-1041: all documents on file.
Loan LN-1042: missing appraisal.
Output:
{"institution": "Harbor Savings Bank", "total_assets": 970000, "total_liabilities": 940000, "loan_review": [{"loan_id": "LN-1041", "documentation": "complete"}, {"loan_id": "LN-1042", "documentation": "incomplete"}]}

### Example 2
Input:
Institution: Cedar Valley Credit Union
Assets: Securities 310,500; Cash 45,250
Liabilities: Member shares 290,000
Loan CV-77: complete.
Output:
{"institution": "Cedar Valley Credit Union", "total_assets": 355750, "total_liabilities": 290000, "loan_review": [{"loan_id": "CV-77", "documentation": "complete"}]}
