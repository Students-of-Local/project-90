---
name: rate-metrics-b
description: Compute a rate, percentage, or average metric from counts or amounts using a stated formula and return one JSON object.
---

# Rate, Percentage and Average Metrics (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else (no prose, no markdown fences):

{"metric": "<metric name>", "formula": "<formula as text>", "numerator": <number>, "denominator": <number>, "result": <number>, "unit": "<unit>"}

- metric: the metric name exactly as the request names it, as a string.
- formula: the formula you applied, as a string.
- numerator and denominator: the two numbers used, as JSON numbers (not strings).
- result: the computed value as a JSON number, rounded to 2 decimal places (or more if the input asks for it).
- unit: "%" for percentages and rates, "ratio" for turns, or the unit of the average.

## Steps

1. Read the request. Identify the metric name.
2. Pick the formula from the table below.
3. Take the numerator and denominator from the input. Use the numbers as given.
4. Compute result = numerator / denominator, multiplied by 100 for percentages and rates. For an average, result = sum / count.
5. Round result to 2 decimal places.
6. Write the JSON object using the output format.

## Formulas

- On-time delivery rate = on-time deliveries / total deliveries x 100 (unit "%").
- Order fulfillment rate = orders fulfilled completely / total orders x 100 (unit "%").
- Fill rate = units shipped / units ordered x 100 (unit "%").
- Inventory turns = cost of goods sold / average inventory (unit "ratio").
- Defect percentage = defective units / total units produced x 100 (unit "%").
- Average = sum of values / number of values (unit as given).

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any text outside the JSON object.
- Do not put numbers in quotes. Write 12.5, not "12.5".
- Do not swap numerator and denominator. The numerator is the part, the denominator is the whole.
- Do not multiply by 100 for inventory turns.
- Do not divide by zero. If the denominator is 0, the output is still the JSON object with result 0 and a formula that says "undefined: denominator is zero".
- Do not invent counts that are not in the input.

## Examples

### Example 1
Input: On-time delivery rate: 47 of 50 deliveries arrived on time.
Output:
{"metric": "On-time delivery rate", "formula": "on-time deliveries / total deliveries x 100", "numerator": 47, "denominator": 50, "result": 94.00, "unit": "%"}

### Example 2
Input: Defect percentage: 8 defective units out of 320 produced.
Output:
{"metric": "Defect percentage", "formula": "defective units / total units produced x 100", "numerator": 8, "denominator": 320, "result": 2.50, "unit": "%"}

### Example 3
Input: Average: values 4, 6, 9, 11 (count 4).
Output:
{"metric": "Average", "formula": "sum of values / number of values", "numerator": 30, "denominator": 4, "result": 7.50, "unit": "value"}
