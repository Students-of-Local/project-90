---
name: s0167
description: Compute total duty and tariff payment owed on a shipment from its invoice lines and rates.
---

# Calculate Duty and Tariff Payments (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"shipment_id": "<shipment id copied exactly>", "currency": "USD", "total_duty": <number>, "total_payment": <number>}

No markdown fences. No extra prose.

## Steps

1. Copy the shipment identifier exactly, keeping its original capitalization.
2. For each line, read declared_value, base_rate (percent) and additional_rate (percent, zero if none).
3. For each line, duty = declared_value * (base_rate + additional_rate) / 100.
4. total_duty = sum of all line duties.
5. total_payment = total_duty.
6. Round total_duty and total_payment to 2 decimal places.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat 10.0% as 10; divide the percent by 100.
- Do not drop any line.
- Remove thousands separators but keep every digit: 12,000 becomes 12000.

## Examples

### Example 1
Input:
Shipment SH-40821. Line 1: declared value 12,000 USD, base rate 10.0%, additional tariff 3.5%. Line 2: declared value 4,500 USD, base rate 5.0%, no additional tariff.
Output:
{"shipment_id": "SH-40821", "currency": "USD", "total_duty": 1792.50, "total_payment": 1792.50}

### Example 2
Input:
Shipment Harbor Supply Co 77. Line 1: declared value 2,000 USD, base rate 0%, additional tariff 25%.
Output:
{"shipment_id": "Harbor Supply Co 77", "currency": "USD", "total_duty": 500.00, "total_payment": 500.00}
