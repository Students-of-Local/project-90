---
name: s1219
description: Compute the total payable and the payment method for freight, insurance and other charges on one shipment.
---

# Pay Freight and Insurance Charges (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"shipment_ref": "<copied ref>", "payee": "<copied payee>", "total_payable": <number>, "payment_method": "<wire|ach|check>", "lines": [{"charge_type": "<freight|insurance|other>", "amount_due": <number>}]}

## Steps

1. Copy shipment_ref and payee exactly, with original capitalization.
2. For each charge, in input order, take base_amount and tax_rate_percent. Tax is base_amount times tax_rate_percent divided by 100.
3. amount_due = base_amount + tax - prepaid_amount.
4. total_payable = the sum of all amount_due values.
5. payment_method is the method named in the statement, copied as one of wire, ach, check.
6. Keep every decimal digit. Do not drop thousands separators' digits: 1,250 becomes 1250.

## Traps

- Do not wrap the output in fences.
- Do not subtract prepaid amounts from a line that has none.
- Do not treat the tax rate as a fraction; 5 means 5%.

## Example

Input: Shipment SHP-40817 payable to Harbor Freight Lines. Ocean freight 1,250 dollars, 0% tax, 250 prepaid. Cargo insurance 80 dollars, 5% tax, nothing prepaid. Paid by wire.
Output:
{"shipment_ref": "SHP-40817", "payee": "Harbor Freight Lines", "total_payable": 1084.0, "payment_method": "wire", "lines": [{"charge_type": "freight", "amount_due": 1000.0}, {"charge_type": "insurance", "amount_due": 84.0}]}
