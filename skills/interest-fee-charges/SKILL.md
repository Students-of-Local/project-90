---
name: interest-fee-charges
description: Compute interest charges, fees, service charges, discounts, principal, equity and the resulting balance due from account terms and transactions.
---

# Interest, Fees and Balances (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, amounts as strings with two decimals:

{"interest_charge": "0.00", "fees": "0.00", "service_charge": "0.00", "discount": "0.00", "principal": "0.00", "equity": "0.00", "balance_due": "0.00"}

No markdown fences. No extra prose.

## Steps

1. Read the account terms: principal, annual rate (percent), fees, service charge, discount, equity.
2. Interest charge = principal * (annual rate / 100) / 12, rounded to 2 decimals (half up).
3. Fees = sum of all listed fee amounts.
4. Service charge = the stated service charge amount.
5. Discount = the stated discount amount, entered as a positive number.
6. Principal = the stated principal.
7. Equity = the stated equity amount.
8. balance_due = principal + interest_charge + fees + service_charge - discount - equity, rounded to 2 decimals.
9. Check that balance_due is consistent with steps 2-8 before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the output skeleton.
- Do not put discount or equity as negative numbers; subtract them in balance_due.
- Do not use a yearly rate directly; divide by 12 for the monthly interest.

## Examples

### Example 1
Input: principal 1000.00, annual rate 12, fees 5.00, service charge 2.00, discount 10.00, equity 0.00.
Output:
{"interest_charge": "10.00", "fees": "5.00", "service_charge": "2.00", "discount": "10.00", "principal": "1000.00", "equity": "0.00", "balance_due": "1007.00"}

### Example 2
Input: principal 500.00, annual rate 24, fees 0.00, service charge 0.00, discount 0.00, equity 50.00.
Output:
{"interest_charge": "10.00", "fees": "0.00", "service_charge": "0.00", "discount": "0.00", "principal": "500.00", "equity": "50.00", "balance_due": "460.00"}
