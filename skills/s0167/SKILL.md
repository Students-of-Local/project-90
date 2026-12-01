---
name: s0167
description: Compute duty and tariff payments owed on a shipment from its declared value and stated rates.
---

# Customs Duty and Tariff Calculation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"shipment_id": "<id>", "currency": "USD", "assessed_value": <number>, "duty_amount": <number>, "tariff_amount": <number>, "total_payment": <number>}

## Steps

1. Copy the shipment identifier exactly.
2. assessed_value = declared value (USD).
3. duty_amount = assessed_value * duty_rate / 100, rounded to 2 decimals.
4. tariff_amount = assessed_value * tariff_rate / 100, rounded to 2 decimals.
5. total_payment = duty_amount + tariff_amount, rounded to 2 decimals.
6. Use numbers, not strings. Use currency "USD".

## Traps

- Do not wrap output in fences.
- Percent rates are divided by 100; do not use the raw percent as a fraction.
- Do not add extra keys.

## Example

Input: Shipment SH-1, declared value 1000, duty 5%, tariff 10%.
Output: {"shipment_id": "SH-1", "currency": "USD", "assessed_value": 1000.0, "duty_amount": 50.0, "tariff_amount": 100.0, "total_payment": 150.0}
