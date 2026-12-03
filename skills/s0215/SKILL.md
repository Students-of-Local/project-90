---
name: s0215
description: Compute the license fee to collect and the payment status for a license application from a fee schedule and payment record.
---

# Collect Fees for Licenses (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"applicant": "...", "license_type": "...", "fee_due": 0.0, "amount_paid": 0.0, "balance_due": 0.0, "collection_status": "..."}

No markdown fences. No prose.

## Steps

1. Copy the applicant name exactly as written, with its original capitalization.
2. Set license_type to one of: business_permit, professional_license, trade_license, alcohol_license. Match the phrase in the input.
3. Read base_fee, surcharge (0 if absent), waiver_percent (0 if absent) and amount_paid.
4. fee_due = (base_fee + surcharge) * (1 - waiver_percent / 100), rounded to 2 decimals.
5. amount_paid = the paid amount, rounded to 2 decimals.
6. balance_due = fee_due - amount_paid, never below 0, rounded to 2 decimals.
7. collection_status: "unpaid" if amount_paid is 0; "paid_in_full" if balance_due is 0; otherwise "partially_paid".

## Traps (Do Not Do These)

- Do not apply the waiver to the base fee only; it applies to base plus surcharge.
- Do not write the percent as a fraction in the output; the output holds dollar amounts.
- Do not make balance_due negative when a payment exceeds the fee.
- Do not wrap output in fences.

## Examples

### Example 1
Input: Harbor Supply Co applied for a trade license. Base fee $250.00, late surcharge $40.00, waiver 10%. Paid $100.00 so far.
Output:
{"applicant": "Harbor Supply Co", "license_type": "trade_license", "fee_due": 261.0, "amount_paid": 100.0, "balance_due": 161.0, "collection_status": "partially_paid"}

### Example 2
Input: Quillon Works filed a professional license application. Base fee $180.00, no surcharge, no waiver. Nothing paid yet.
Output:
{"applicant": "Quillon Works", "license_type": "professional_license", "fee_due": 180.0, "amount_paid": 0.0, "balance_due": 180.0, "collection_status": "unpaid"}
