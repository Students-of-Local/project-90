---
name: s1084
description: Compose customer statement and discrepancy correspondence (discrepancies, outstanding unpaid items, mailing) as a structured JSON object.
---

# Customer Statement and Discrepancy Correspondence (s1084)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"customer_name": "...", "account_number": "...", "statement_date": "YYYY-MM-DD", "discrepancy_total": 0.00, "unpaid_total": 0.00, "amount_owed": 0.00, "mailing_method": "first_class|certified", "mail_date": "YYYY-MM-DD"}

## Steps

1. Copy the customer name, account number, and mailing method exactly as written.
2. Convert the statement date and mail date to YYYY-MM-DD.
3. discrepancy_total = sum of all discrepancy amounts.
4. unpaid_total = sum of all unpaid item amounts.
5. amount_owed = ending balance + discrepancy_total + unpaid_total.
6. Keep two decimal places for every amount.

## Traps (Do Not Do These)

- Do not wrap output in fences.
- Do not add keys.
- Do not drop digits from the account number.
- Do not treat "regular mail" as anything but first_class.

## Examples

### Example 1
Input: Customer Maria Okonkwo, account CHK-70412, statement 2026-02-28, ending balance 1243.50, discrepancy 86.25, unpaid item 212.00, sent first class on 2026-03-02.
Output:
{"customer_name": "Maria Okonkwo", "account_number": "CHK-70412", "statement_date": "2026-02-28", "discrepancy_total": 86.25, "unpaid_total": 212.00, "amount_owed": 1541.75, "mailing_method": "first_class", "mail_date": "2026-03-02"}
