---
name: rate-metrics
description: Compute a rate, percentage or average from stated counts and amounts and return one JSON object with the formula and result.
---

# Rate, Percentage and Average Metrics (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no markdown fences, no prose outside it:

{"metric": "<name>", "formula": "<formula with the given names>", "numerator": <number>, "denominator": <number>, "result": <number>, "unit": "percent" | "ratio" | "count" | "average"}

## Steps

1. Identify the metric name from the request.
2. Pick the formula from the table below and write it in `formula`.
3. Read the numerator and denominator values from the input. Use only numbers given in the input.
4. Compute `result`:
   - percent: numerator / denominator * 100
   - ratio (rate, fill rate, turns): numerator / denominator
   - average: sum of values / count of values (then numerator = sum, denominator = count)
   - count: a plain count, numerator = count, denominator = 1
5. Round `result` to 2 decimal places.
6. Check the arithmetic once more, then output the JSON object.

## Formula Table

- On-time delivery rate = on-time deliveries / total deliveries * 100 (percent)
- Order fulfillment rate = orders fulfilled complete / orders received * 100 (percent)
- Fill rate = units shipped from stock / units ordered * 100 (percent)
- Inventory turns = cost of goods sold / average inventory (ratio)
- Defect percentage = defective units / units produced * 100 (percent)
- Average of values = sum / count (average)

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not use a number that is not in the input.
- Do not put the percent sign in `result`; `unit` carries it.
- Do not divide by zero; if the denominator is 0, the input is invalid.
- Do not swap numerator and denominator.

## Examples

### Example 1
Input: 180 of 200 deliveries arrived on time. Compute the on-time delivery rate.
Output:
{"metric": "on-time delivery rate", "formula": "on-time deliveries / total deliveries * 100", "numerator": 180, "denominator": 200, "result": 90.00, "unit": "percent"}

### Example 2
Input: Of 4,000 units produced, 52 were defective. Compute the defect percentage.
Output:
{"metric": "defect percentage", "formula": "defective units / units produced * 100", "numerator": 52, "denominator": 4000, "result": 1.30, "unit": "percent"}
