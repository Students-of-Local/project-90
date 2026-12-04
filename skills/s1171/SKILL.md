---
name: s1171
description: Compute closing balances and commissions from an office ledger excerpt.
---

# Compute Balances and Totals (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys and no others:

{"account_name": "<string>", "closing_balance": <number>, "commission": <number>}

No markdown fences, no prose before or after.

## Steps

1. Copy the account name exactly as written in the header, keeping original capitalization and spacing.
2. Start from the opening balance. Read it as a signed number.
3. For each transaction line: a debit (charge, withdrawal, dr) ADDS its amount to the balance; a credit (deposit, payment, cr) SUBTRACTS its amount from the balance.
4. closing_balance is the result after all lines, rounded to 2 decimals.
5. Find the commission rate. A rate written as a percent (4.5%) is divided by 100 before multiplying (4.5% -> 0.045).
6. Remove thousands separators from the sales total: 233,000 becomes 233000 (keep every digit; each comma stands for three digits).
7. commission = sales_total x rate, rounded to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not subtract debits and add credits; debits increase the balance here.
- Do not write the rate as 4.5 when computing; use 0.045.
- Do not drop digits when removing commas.
- Do not change the account name's capitalization.

## Examples

### Example 1
Input:
Account: Harbor Supply Co
Opening balance: 1200.50
Debit 2026-01-04: 300
Credit 2026-01-09: 125.25
Commission rate: 4.5%
Sales total: 233,000

Output:
{"account_name": "Harbor Supply Co", "closing_balance": 1375.25, "commission": 10485.00}

### Example 2
Input:
Account: Quillon Depot
Opening balance: 80
Credit 2026-02-01: 20
Commission rate: 2%
Sales total: 1,500

Output:
{"account_name": "Quillon Depot", "closing_balance": 60.00, "commission": 30.00}
