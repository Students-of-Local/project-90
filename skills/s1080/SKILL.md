---
name: s1080
description: Maintain a customer loan record: outstanding balance, payments remaining, and status category.
---

# Loan Record Maintenance (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"customer_name": "...", "outstanding_balance": 0.00, "payments_remaining": 0, "status": "current"}

## Steps

1. Copy the customer name exactly as written, with its original capitalization.
2. Read the principal, annual rate percent, term in months, and payments made.
3. Payments remaining = term_months minus payments_made.
4. Outstanding balance is the remaining principal after payments_made level monthly payments at the monthly rate (rate/12/100). Round to 2 decimals.
5. Map the status text: `current` or `late` stays as is; `paid off` or `paid` becomes `paid_off`. Otherwise use the closest of the three values.
6. Check every field before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the customer name's capitalization.
- Do not write the status as `paid off` with a space; use `paid_off`.
- Do not round intermediate values; round only the final balance.

## Examples

### Example 1
Input:
Customer: Harbor Supply Co. Principal 12000, annual rate 6 percent, term 24 months, payments made 6, status current.
Output:
{"customer_name": "Harbor Supply Co", "outstanding_balance": 9335.17, "payments_remaining": 18, "status": "current"}

### Example 2
Input:
Customer: Quillon Ridge LLC. Principal 5000, annual rate 0 percent, term 10 months, payments made 10, status paid off.
Output:
{"customer_name": "Quillon Ridge LLC", "outstanding_balance": 0.00, "payments_remaining": 0, "status": "paid_off"}
