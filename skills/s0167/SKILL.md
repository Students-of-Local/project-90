---
name: s0167
description: Compute duty and tariff payments owed per line and in total from shipment line items with declared values and rates.
---

# Calculate Duty and Tariff Payments (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys in this order: lines, total_duty, total_tariff, total_owed.
Each element of lines has keys: description, duty_amount, tariff_amount, line_total.
No markdown fences. No extra prose.

## Steps

1. Read every line item. Copy each description exactly, with its original capitalization.
2. For each line, take declared_value, duty_rate_pct and tariff_rate_pct.
3. duty_amount = declared_value * duty_rate_pct / 100.
4. tariff_amount = declared_value * tariff_rate_pct / 100.
5. line_total = duty_amount + tariff_amount.
6. total_duty = sum of duty_amount. total_tariff = sum of tariff_amount. total_owed = sum of line_total.
7. Round every money value to 2 decimal places.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat a percent as a fraction: 2.5 percent means multiply by 0.025.
- Do not drop digits when reading numbers. 1,000 is 1000.
- Keep string facts exactly: "Steel brackets" stays "Steel brackets".

## Examples

### Example 1
Input lines: Steel brackets, value 1000, duty 2.5%, tariff 25%.
Output:
{"lines":[{"description":"Steel brackets","duty_amount":25.0,"tariff_amount":250.0,"line_total":275.0}],"total_duty":25.0,"total_tariff":250.0,"total_owed":275.0}

### Example 2
Input lines: Cotton shirts, value 500, duty 16.5%, tariff 0%.
Output:
{"lines":[{"description":"Cotton shirts","duty_amount":82.5,"tariff_amount":0.0,"line_total":82.5}],"total_duty":82.5,"total_tariff":0.0,"total_owed":82.5}
