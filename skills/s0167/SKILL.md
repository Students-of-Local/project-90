---
name: s0167
description: Calculate duty and tariff payments owed on a shipment from a declared value and a stated rate.
---

# Calculate Duty and Tariff Payments (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"duty_amount": <number>, "fee_amount": <number>, "total_owed": <number>, "currency": "<ISO code>"}

- All money values are numbers rounded to 2 decimal places.
- total_owed = duty_amount + fee_amount.
- currency is copied from the input.

## Steps

1. Read the declared value, the duty rate, and any fee rule in the input.
2. Duty: if the rate is a percent, duty_amount = value * rate / 100. If the rate is a fixed per-unit amount, duty_amount = units * rate.
3. Fee: if the input states a fee rate as a percent of value, fee_amount = value * fee_rate / 100. If no fee is stated, fee_amount = 0.
4. total_owed = duty_amount + fee_amount.
5. Round each money field to 2 decimal places (half up).
6. Check the output against the schema before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add fields that are not in the schema.
- Do not use a rate that is not in the input.
- Do not write numbers as strings.

## Examples

### Example 1
Input: value 1000.00 USD, duty rate 5 percent, fee rate 0.3 percent.
Output: {"duty_amount": 50.00, "fee_amount": 3.00, "total_owed": 53.00, "currency": "USD"}

### Example 2
Input: 200 units, fixed duty 1.25 per unit, no fee, currency EUR.
Output: {"duty_amount": 250.00, "fee_amount": 0.00, "total_owed": 250.00, "currency": "EUR"}
