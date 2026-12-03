---
name: s1171
description: Compute a balance, total, or commission from a set of account records.
---

# Compute Balances, Totals, or Commissions (Project 90)

## Output Format

Return only a JSON object with keys `account_name`, `balance`, `commission`. No markdown fences, no prose.

## Steps

1. Copy the account name exactly as written, keeping original capitalization.
2. Start with the opening balance.
3. For each transaction: a credit adds its amount, a debit subtracts it.
4. Commission = sales_total times commission_rate_percent divided by 100.
5. Round balance and commission to 2 decimals.
6. Remove thousands separators but keep every digit: `233,000` becomes `233000`.

## Traps

- Do not wrap output in fences.
- A debit reduces the balance; never add it.
- Keep the rate as a percent: 4% means divide by 100.

## Examples

Input: Account: Harbor Supply Co. Opening 1200.50. Deposit 300. Withdrawal 125.25. Sales 5000 at 4%.
Output: {"account_name": "Harbor Supply Co", "balance": 1375.25, "commission": 200.0}
