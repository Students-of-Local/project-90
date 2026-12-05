---
name: s1080
description: Process and maintain customer loan records - compute outstanding principal, next due date and loan status from a loan ledger extract.
---

# Process and maintain records of customer loans (Project 90)

## Output Format

Return ONLY one JSON object with exactly these keys, no markdown fences, no prose:

{"loan_id": "...", "customer_name": "...", "outstanding_principal": 0.0, "next_due_date": "YYYY-MM-DD", "status": "current"}

## Steps

1. Copy `loan_id` exactly as written in the ledger, character for character.
2. Copy `customer_name` exactly, keeping original capitalization and any middle initial.
3. Outstanding principal = original principal minus principal already repaid. Use the amount stated as principal repaid, unchanged.
4. Next due date = first due date advanced by one calendar month for each payment already made. Write it as YYYY-MM-DD.
5. Status: use the stated loan state. `paid_off` if the balance is zero, otherwise the stated state.
6. Remove thousands separators from numbers but keep every digit (`12,000` becomes `12000`).

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed above.
- Do not change the capitalization of names or IDs.
- Do not treat `current` and `in good standing` as different statuses; both mean `current`.
- Do not drop digits when removing commas.

## Examples

### Example 1
Input: Loan LN-40217 for Maren J. Oyelaran. Original principal 12,000 dollars. Principal repaid to date 1,480.25 dollars. First due date 2025-01-05. Six payments made. Loan is current.
Output:
{"loan_id": "LN-40217", "customer_name": "Maren J. Oyelaran", "outstanding_principal": 10519.75, "next_due_date": "2025-07-05", "status": "current"}

### Example 2
Input: Loan LN-51088 for Harbor Supply Co. Original principal 5000 dollars. Principal repaid 5000 dollars. First due date 2024-03-10. Twelve payments made. Loan is paid off.
Output:
{"loan_id": "LN-51088", "customer_name": "Harbor Supply Co", "outstanding_principal": 0.0, "next_due_date": "2025-03-10", "status": "paid_off"}
