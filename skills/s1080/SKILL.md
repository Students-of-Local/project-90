---
name: s1080
description: Process one customer loan posting and report the updated loan record (balance, interest, fees, status, next due date) as JSON.
---

# Process a Customer Loan Posting (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys and no extra keys, no markdown fences, no prose:

{"loan_id": "<loan id copied exactly>", "status": "current" | "late" | "paid_off", "outstanding_principal": <number>, "interest_accrued": <number>, "fees_outstanding": <number>, "next_due_date": "YYYY-MM-DD"}

## Steps

1. Copy the loan id exactly as printed, character for character, including capitalization and dashes.
2. Read the product, original principal, annual rate, term, first due date, late fee and unpaid fees.
3. Remove thousands separators from money amounts but keep every digit: 233,000 becomes 233000.
4. Read the posting: its date, amount tendered, and payment kind.
5. Start the balance at the original principal. For each prior payment in order, interest is balance times monthly rate (annual rate divided by 100 and by 12); the rest of the payment reduces principal.
6. Apply the posting. A regular or extra_principal posting pays this month's interest first, then reduces principal. A payoff clears the balance.
7. status: paid_off if the balance is zero after posting; otherwise late if the posting date is after the due date for the installment being paid, otherwise current.
8. next_due_date: the first due date moved forward one month for each installment already posted.
9. Round money to two decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write a status other than the three listed values.
- Do not drop digits when removing commas: 233,000 is 233000, not 23300.
- Do not copy the loan id with any spacing or case changed.
- Do not treat the rate as a fraction: 6.0% is 6.0, not 0.06, in the rate field.

## Examples

### Example 1
Input: Customer Mira Tallgrove, loan LN-40218-B, auto, original 24,000, rate 6.0%, term 36 months, first due 2025-02-01. Prior payment 2025-02-01 of 739.19. Posting 2025-03-03, regular, tendered 1000.
Output:
{"loan_id": "LN-40218-B", "status": "current", "outstanding_principal": 23300.19, "interest_accrued": 120.00, "fees_outstanding": 0.0, "next_due_date": "2025-04-01"}

### Example 2
Input: Loan HV-7790-C, home equity, original 150000, rate 4.5%, term 180 months, first due 2024-06-15. No prior payments. Posting 2024-07-20, payoff, tendered 150000, unpaid fees 40.
Output:
{"loan_id": "HV-7790-C", "status": "paid_off", "outstanding_principal": 0.0, "interest_accrued": 562.50, "fees_outstanding": 40.0, "next_due_date": "2024-06-15"}
