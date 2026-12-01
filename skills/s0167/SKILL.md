---
name: s0167
description: Calculate total duty and tariff owed on a shipment from declared value and duty rate.
---

# Calculate Duty and Tariff Payments (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with exactly these keys, no fences, no prose:
{"shipment_id": "<id>", "duty_owed": <number>, "currency": "USD"}

## Steps

1. Read the shipment id.
2. Read the declared customs value (dollars).
3. Read the duty rate as a percent.
4. Read the flat fee, or 0 if none is stated.
5. Compute duty = customs_value * duty_rate / 100 + flat_fee.
6. Round duty_owed to two decimal places.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write the rate as a fraction; divide the percent by 100 once.
- Do not add any keys not listed above.

## Examples

### Example 1
Input: Shipment SH-1001, declared value 2500.00 USD, duty rate 4.5%, flat fee 25.00 USD.
Output: {"shipment_id": "SH-1001", "duty_owed": 137.5, "currency": "USD"}

### Example 2
Input: Shipment SH-2044, declared value 780.50 USD, duty rate 12%, no flat fee.
Output: {"shipment_id": "SH-2044", "duty_owed": 93.66, "currency": "USD"}
