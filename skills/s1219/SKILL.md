---
name: s1219
description: Compute total payable and payment method for each freight, insurance and other charge on a forwarding statement.
---

# Freight Charge Payment Arrangement (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"shipment_ref": "<copied shipment reference>", "total_payable": <number>, "payment_arrangements": [{"charge_type": "<freight|insurance|other>", "amount": <number>, "payment_method": "<prepaid|collect|third_party>"}]}

No markdown fences. No extra prose.

## Steps

1. Copy the shipment reference exactly as written, keeping original capitalization.
2. For each charge line, copy the charge type, amount and payment method.
3. Map the charge type: freight, insurance, or other (handling, documentation, other charge).
4. Map the payment method: prepaid, collect, or third_party.
5. total_payable is the sum of all charge amounts. Remove thousands separators but keep every digit.
6. Keep one payment_arrangements entry per charge line, in input order.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the shipment reference case (SHP-40817 stays SHP-40817).
- Do not drop digits when removing commas: 1,250.50 becomes 1250.50.
- Do not invent charge lines.

## Examples

### Example 1
Input: Shipment SHP-40817. Freight 1,250.50 prepaid. Insurance 84.25 collect. Handling 40 billed to third party.
Output:
{"shipment_ref": "SHP-40817", "total_payable": 1374.75, "payment_arrangements": [{"charge_type": "freight", "amount": 1250.5, "payment_method": "prepaid"}, {"charge_type": "insurance", "amount": 84.25, "payment_method": "collect"}, {"charge_type": "other", "amount": 40, "payment_method": "third_party"}]}
