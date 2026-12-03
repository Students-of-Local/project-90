---
name: s1147
description: Decide check cashing and credit card advance outcomes at a gaming cage and compute cash paid to the patron.
---

# Cash Checks and Process Credit Card Advances (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these four keys, no prose, no markdown fences:

{"patron_name": "<name>", "check_decision": "<cashed|refused|held>", "advance_decision": "<approved|denied>", "cash_paid": <integer>}

## Steps

1. Copy the patron name exactly as written, keeping original capitalization.
2. Check decision:
   - If bank_status is "clears" AND id_status is "verified": check_decision = "cashed".
   - If bank_status is "returned": check_decision = "refused".
   - Otherwise (pending, or ID not verified): check_decision = "held".
3. Advance decision:
   - approved only if card_status is "accepted" AND requested_amount is at most daily_limit.
   - Otherwise denied.
4. cash_paid:
   - Start at 0.
   - If check_decision is "cashed", add face_amount.
   - If advance_decision is "approved", add requested_amount.
   - Output as a plain integer, digits only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write currency symbols or commas in cash_paid.
- Do not change the patron name's capitalization.
- A requested advance equal to the daily limit is still within limit (approved if accepted).
- A returned check is refused even if the advance is approved.

## Examples

### Example 1
Input: Patron: Maren Holloway, ID verified. Check $1500, bank clears. Advance $800 requested, daily limit $1000, card accepted.
Output: {"patron_name": "Maren Holloway", "check_decision": "cashed", "advance_decision": "approved", "cash_paid": 2300}

### Example 2
Input: Patron: Tobias Reyne, ID expired. Check $400, bank returned. Advance $200 requested, daily limit $500, card declined.
Output: {"patron_name": "Tobias Reyne", "check_decision": "refused", "advance_decision": "denied", "cash_paid": 0}
