---
name: s1458
description: Maintain a light truck driver's vehicle log, cargo records, and billing statement and report the summary totals as one JSON object.
---

# Maintain Driver Records (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"driver": "<driver name>", "vehicle": "<unit id>", "total_hours": <number>, "total_cargo_kg": <number>, "billed_total": <number>, "noncompliant_count": <integer>}

No markdown fences. No extra prose.

## Steps

1. Copy the driver name and vehicle unit exactly, with original capitalization.
2. total_hours: add every log entry's hours driven. Keep decimals.
3. total_cargo_kg: add every cargo line's weight in kilograms. Remove thousands separators; keep every digit (`1,200` becomes `1200`).
4. billed_total: subtotal plus tax. Tax is subtotal times the tax rate divided by 100.
5. noncompliant_count: count log entries whose status is noncompliant (phrases such as "over limit" or "violation"). A status of "within limit" or "ok" is compliant and is not counted.
6. Round money and weight to two decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop digits when removing commas.
- Do not change capitalization of the driver name or vehicle unit.
- Do not count compliant entries as noncompliant.

## Examples

### Example 1
Input: Driver Marlow Greaves, Unit 14. Log hours 7.5 (within limit), 11.25 (over limit). Cargo: Ceramic tiles 1,200 kg, Copper pipe 450.5 kg. Subtotal 830.0, tax 8%.
Output:
{"driver": "Marlow Greaves", "vehicle": "Unit 14", "total_hours": 18.75, "total_cargo_kg": 1650.5, "billed_total": 896.4, "noncompliant_count": 1}
