---
name: s0126
description: Examine an institution's balance sheet, income and expense accounts, and loan documentation; recompute totals and confirm assets and liabilities.
---

# Financial Examination Confirmation (Project 90, <= 3B Tier)

The input is an examination packet. Your work is to recompute, test and reconcile. Never copy a stated total as the answer; recompute it.

## Output Format

Return one JSON object with these keys, in this order, and nothing else. No markdown fences.

{"institution": ..., "total_assets_recomputed": ..., "total_liabilities_recomputed": ..., "balance_identity": ..., "loan_reconciliation": ..., "net_income_recomputed": ..., "findings": [...]}

## Steps

1. Copy the institution name exactly as written in the packet header, with its suffix.
2. Total assets: add cash and due, securities, net loans, premises and other assets. Use the balance sheet line values. Keep every digit.
3. Total liabilities: add deposits, borrowings and other liabilities.
4. Balance identity: if total assets equals total liabilities plus equity, write "balanced"; otherwise "unbalanced". Use the equity line as printed.
5. Loan reconciliation: compare the net loans line on the balance sheet with the loan register gross total minus the allowance. If they are equal, write "reconciled"; otherwise "difference".
6. Net income recomputed: interest income minus interest expense, plus noninterest income, minus noninterest expense.
7. Findings: one entry per item, in this order: total_assets, total_liabilities, balance_identity, loan_file_total, documentation, collateral, net_income. Status is "confirmed" when the stated figure matches your recomputed figure (or the document status is complete or perfected), otherwise "not_confirmed".

## Traps

- Do not write "within" or approximate matches: a difference of any size is not confirmed.
- Thousands separators: 52,300 becomes 52300. Keep every digit.
- Do not drop a line that looks small; every listed asset and liability counts.
- Do not invent items that are not in the packet.

## Example

Input packet: Harbor Savings Bank, assets 4120+18650+52300+1980+2210, liabilities 71200+4500+1350, equity 3210.
Output: {"institution": "Harbor Savings Bank", "total_assets_recomputed": 79260, "total_liabilities_recomputed": 77050, "balance_identity": "unbalanced", "loan_reconciliation": "difference", "net_income_recomputed": 920, "findings": [{"item": "total_assets", "status": "confirmed"}, {"item": "total_liabilities", "status": "confirmed"}, {"item": "balance_identity", "status": "not_confirmed"}, {"item": "loan_file_total", "status": "not_confirmed"}, {"item": "documentation", "status": "not_confirmed"}, {"item": "collateral", "status": "not_confirmed"}, {"item": "net_income", "status": "confirmed"}]}
