---
name: s1147
description: Compute the cash-out record for a gambling cage check cashing or credit card advance request.
---

# Cash Checks and Credit Card Advances (Gambling Cage)

## Output Format

Return ONE JSON object, no markdown fences, no prose, with exactly these keys:

{"patron_name": "...", "transaction_type": "check_cash" or "credit_advance", "approved_amount": 0.00, "fee_amount": 0.00, "net_cash_paid": 0.00, "disposition": "approved" or "partial" or "declined"}

## Steps

1. Copy the patron name exactly, with its original capitalization.
2. Copy transaction_type from the record: check_cash or credit_advance.
3. Work out the approved amount: the smaller of requested_amount, instrument_face_value and max_cash_limit.
4. fee_amount = approved_amount x fee_percent / 100.
5. net_cash_paid = approved_amount - fee_amount.
6. disposition: "declined" if the account is self_excluded or flagged without a supervisor override; "partial" if approved_amount is less than requested_amount; otherwise "approved".
7. Write numbers with two decimals and no thousands separators. Keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not drop digits when reading amounts such as 233,000 (it is 233000).
- fee_percent is a percent: 2.5 means 2.5%, so divide by 100.
- "partial" means approved is below the requested amount, not merely below the limit.
- A supervisor override lets a flagged account proceed.

## Examples

Input: Patron Maren Oduya (good standing) requests a check cash of 4000. Instrument face value 4000, fee 2.5%, max cash limit 10000, no override.
Output: {"patron_name": "Maren Oduya", "transaction_type": "check_cash", "approved_amount": 4000.00, "fee_amount": 100.00, "net_cash_paid": 3900.00, "disposition": "approved"}

Input: Harbor Supply Co contact Liam Tessaro requests a credit card advance of 12000, card limit 8000, fee 3%, max cash limit 10000, account flagged, supervisor override recorded.
Output: {"patron_name": "Liam Tessaro", "transaction_type": "credit_advance", "approved_amount": 8000.00, "fee_amount": 240.00, "net_cash_paid": 7760.00, "disposition": "partial"}
