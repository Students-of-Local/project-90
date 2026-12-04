---
name: s0167
description: Compute duty and tariff payments owed per line item and in total for a shipment, from customs values and rates.
---

# Calculate Duty and Tariff Payments (Project 90, <= 3B Tier)

You receive a shipment document with an importer name, a currency, and line items. Each line gives a customs value, a base duty rate, and optionally an additional tariff rate. Compute the amounts owed.

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"importer": "<importer exactly as written>", "currency": "<USD|EUR|GBP|CAD>", "lines": [{"item": "<item exactly as written>", "duty_amount": <number>, "additional_tariff_amount": <number>, "total_amount": <number>}], "total_duty_and_tariff": <number>}

## Steps

1. Copy the importer name character for character, keeping its original capitalization and any suffix.
2. Copy the currency code as the enum value.
3. For each line item, in input order:
   a. Copy the item description exactly as written.
   b. Read the customs value. Remove thousands separators and keep every digit. `233,000` becomes `233000`.
   c. Read the base duty rate as a percentage number. `3.5%` is 3.5.
   d. Read the additional tariff rate. If none is stated, use 0.
   e. duty_amount = customs_value * duty_rate / 100.
   f. additional_tariff_amount = customs_value * additional_tariff_rate / 100.
   g. total_amount = duty_amount + additional_tariff_amount.
4. total_duty_and_tariff = sum of every line's total_amount.
5. Round every amount to 2 decimal places. Use plain numbers, never strings.

## Traps (Do Not Do These)

- Do not put a percent sign in any number. 3.5% is the number 3.5.
- Do not drop digits when removing commas. Each comma stands for three digits.
- Do not treat a missing additional tariff as a nonzero rate. Missing means 0.
- Do not reorder lines, drop lines, or merge lines.
- Do not change the capitalization of the importer or item text.
- Do not output the rates in the lines; only amounts.

## Examples

### Example 1
Input:
Importer: Harbor Supply Co. Currency: USD.
Line 1: Steel fasteners, customs value 12,000, duty rate 3.5%, additional tariff 25%.
Line 2: Cotton towels, customs value 4,500, duty rate 7%, no additional tariff.
Output:
{"importer": "Harbor Supply Co", "currency": "USD", "lines": [{"item": "Steel fasteners", "duty_amount": 420.0, "additional_tariff_amount": 3000.0, "total_amount": 3420.0}, {"item": "Cotton towels", "duty_amount": 315.0, "additional_tariff_amount": 0.0, "total_amount": 315.0}], "total_duty_and_tariff": 3735.0}

### Example 2
Input:
Importer: Quillon Depot Ltd. Currency: GBP.
Line 1: Ceramic tile, customs value 233,000, duty rate 6.25%, additional tariff 0%.
Output:
{"importer": "Quillon Depot Ltd", "currency": "GBP", "lines": [{"item": "Ceramic tile", "duty_amount": 14562.5, "additional_tariff_amount": 0.0, "total_amount": 14562.5}], "total_duty_and_tariff": 14562.5}
