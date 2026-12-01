---
name: rate-metrics
description: Compute a rate, percentage or average from stated counts and return it as one JSON object.
---

# Rate, Percentage and Average Metrics (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no prose, no code fences:

{"metric": "<metric>", "value": <number>, "unit": "<unit>"}

- metric: one of on_time_delivery_rate, fill_rate, inventory_turns, defect_percentage, average.
- value: a JSON number, rounded to 2 decimal places.
- unit: percent for rates and percentages, times for inventory_turns, units for average.

## Steps

1. Find the metric named in the text. Use the cue phrases:
   - on-time delivery / on time delivery -> on_time_delivery_rate
   - fill rate / order fulfillment -> fill_rate
   - inventory turns / turns -> inventory_turns
   - defect percentage / defect rate / defects -> defect_percentage
   - average / mean -> average
2. Find the numerator and denominator counts or amounts as written.
3. Apply the formula for that metric:
   - on_time_delivery_rate, fill_rate, defect_percentage: value = numerator / denominator * 100, unit percent.
   - inventory_turns: value = numerator / denominator, unit times.
   - average: value = numerator / denominator, unit units.
4. Round value to 2 decimal places.
5. Write the JSON object. Check it has exactly the keys metric, value, unit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any words.
- Do not return the fraction when a percentage is asked; multiply by 100.
- Do not swap numerator and denominator.
- Do not return value as a string; it must be a number.

## Examples

### Example 1
Input: On-time delivery: 188 of 200 orders shipped on time. Compute the on-time delivery rate.
Output:
{"metric": "on_time_delivery_rate", "value": 94.00, "unit": "percent"}

### Example 2
Input: Cost of goods sold 1200 units; average inventory 300 units. Compute inventory turns.
Output:
{"metric": "inventory_turns", "value": 4.00, "unit": "times"}
