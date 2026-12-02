---
name: s1080
description: Given a customer loan ledger excerpt, report the maintained loan record as JSON: account number, balance, next due date and status.
---

# Process and Maintain Records of Customer Loans (Project 90, <= 3B Tier)

## Output Format

One JSON object with exactly these keys, no markdown fences, no prose:

{"account_number": "<string>", "balance": <number>, "next_due_date": "YYYY-MM-DD", "status": "current|delinquent|paid_off"}

## Steps

1. Find the loan account number exactly as written. Copy it character for character, with original capitalization.
2. Find the original principal and the total of payments posted. Remove thousands separators but keep every digit: 233,000 becomes 233000.
3. Compute balance = principal minus payments posted. Write it as a plain number with at most two decimals.
4. Copy the next payment due date as YYYY-MM-DD.
5. Set status by its exact rule: "current" when the ledger says current or in good standing; "delinquent" when it says delinquent or past due; "paid_off" when it says paid off or paid in full. Use the status the ledger records, even if the balance looks zero.
6. Output the single JSON object.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not change the capitalization of the account number.
- Do not drop digits when removing commas.

## Examples

### Example 1
Input:
Loan account LN-40817, borrower Harbor Supply Co. Principal 25,000. Payments posted to date 6,400. Next payment due 2026-04-01. Status: current.
Output:
{"account_number": "LN-40817", "balance": 18600, "next_due_date": "2026-04-01", "status": "current"}

### Example 2
Input:
Loan account MX-2205, borrower Blue Ridge Farms. Principal 120000. Payments posted 120000. Next payment due 2026-06-15. Status: paid off.
Output:
{"account_number": "MX-2205", "balance": 0, "next_due_date": "2026-06-15", "status": "paid_off"}
