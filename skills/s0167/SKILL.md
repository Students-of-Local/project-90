---
name: s0167
description: Compute duty and tariff payments per invoice line and in total from a commercial invoice and tariff excerpt.
---

# Customs Duty and Tariff Calculation (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, no fences, no prose:

{"shipment_ref": "<shipment ref>", "currency": "<ISO code>", "lines": [{"line_no": <int>, "base_duty": <number>, "additional_duty": <number>, "line_total": <number>}], "total_duty": <number>}

## Steps

1. Copy shipment_ref and currency exactly as printed in the input.
2. For each invoice line, read value, base duty rate (percent) and additional tariff rate (percent).
3. base_duty = value * base_duty_rate / 100.
4. additional_duty = value * additional_tariff_rate / 100. If no additional tariff applies, it is 0.
5. line_total = base_duty + additional_duty.
6. total_duty = sum of all line_total values.
7. Round every money value to 2 decimal places.
8. Keep every digit of every number. Remove thousands separators: `12,000` becomes `12000`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat a percent as a fraction: 16.5% means 16.5 / 100, not 16.5.
- Do not copy the rate into the duty field.
- Copy string facts with their original capitalization, such as `Harbor Supply Co`.
- Do not drop lines.

## Examples

### Example 1
Input: Shipment SHP-40211, importer Harbor Supply Co, currency USD. Line 1: value 12,000, base rate 16.5%, additional 25.0%, origin China. Line 2: value 4,500, base rate 3.2%, additional 0%, origin Vietnam.
Output:
{"shipment_ref": "SHP-40211", "currency": "USD", "lines": [{"line_no": 1, "base_duty": 1980.0, "additional_duty": 3000.0, "line_total": 4980.0}, {"line_no": 2, "base_duty": 144.0, "additional_duty": 0.0, "line_total": 144.0}], "total_duty": 5124.0}
