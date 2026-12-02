---
name: s0472
description: Turn a stated set of electrical measurements into a short technical summary with computed statistics and a chart specification.
---

# Electrical Test Data Summary and Chart (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, no fences, no prose:

{"measurement_set": "...", "unit": "...", "reporting_date": "YYYY-MM-DD", "count": 0, "mean": 0.0, "minimum": 0.0, "maximum": 0.0, "chart": {"type": "bar", "x_label": "Reading index", "y_label": "<unit>", "values": [0.0]}}

## Steps

1. Copy measurement_set, unit and reporting_date exactly from the input.
2. Read the numeric readings in the order given. Ignore nothing; use all of them.
3. count = number of readings.
4. minimum = smallest reading. maximum = largest reading.
5. mean = sum of readings divided by count.
6. chart.type = "bar". chart.x_label = "Reading index". chart.y_label = the unit.
7. chart.values = the readings in input order.
8. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not change the unit name or the date format.
- Do not reorder the readings.

## Examples

### Example 1
Input: Test set "Bench A" reported on 2026-03-14 gave readings 10, 12, 14, 16 volts.
Output:
{"measurement_set": "Bench A", "unit": "volts", "reporting_date": "2026-03-14", "count": 4, "mean": 13.0, "minimum": 10.0, "maximum": 16.0, "chart": {"type": "bar", "x_label": "Reading index", "y_label": "volts", "values": [10.0, 12.0, 14.0, 16.0]}}
