---
name: rate-metrics-b
description: Extract the numbers for a rate, percentage, turns or average metric and let render.py compute the final JSON.
---

# Rate, Percentage and Average Metrics

You do NOT calculate anything. You only extract values. `render.py` builds the final answer
(formula text, result, rounding, unit).

## Output format

Reply with exactly one JSON object, nothing else:

{"kind": "<kind>", "metric": "<metric>", "numerator": <number>, "denominator": <number>, "unit": "<unit>", "base": "<word>"}

The keys kind, metric, numerator, denominator, unit are required. `base` is only used for `defect`
(leave it out otherwise). Numbers are plain JSON numbers (no quotes, no $, no commas).

## Steps

1. Decide `kind`. CHECK THIS FIRST:
   - `given`: the input text starts with `{` (it is itself a JSON object with keys metric, unit,
     numerator, denominator). ALWAYS use `given` for these, even if the metric says "On-time delivery rate".
   - `on_time`: on-time delivery rate (items arrived on or before the promised date out of total).
   - `fulfillment`: order fulfillment / fill rate (units shipped out of units ordered).
   - `inventory_turns`: cost of goods sold and average inventory.
   - `defect`: defective units out of total units (inspected or produced), "defect %".
   - `average`: sum of values and count of values.
2. Pick numerator and denominator. Numerator is the part, denominator is the whole:
   - on_time: on-time count / total count
   - fulfillment: shipped / ordered
   - inventory_turns: cost of goods sold / average inventory
   - defect: defective / inspected (or total)
   - average: sum of values / count of values
   - given: copy the "numerator" and "denominator" values from the input digit for digit
     (do not swap or retype digits; numerator and denominator can be equal).
3. `metric`: for `given`, copy the input's metric text exactly (keep any `\u2011` escape as it is).
   Otherwise write the metric name in lowercase.
4. `unit`: for `given`, copy the input's unit exactly (e.g. "turns"). For `average`, the unit of the
   values (or "value"). For other kinds write "" (render.py sets it).
5. `base` (defect only): write "inspected" if the input says the units were inspected, otherwise "total".
6. Never divide, multiply or round. Do not invent numbers that are not in the input.

## Examples

Input: Summit Dist. (Line B): 1344 of 1962 units arrived on or before the promised date this month. Compute the on-time delivery rate as a percentage.
Reply:
{"kind": "on_time", "metric": "on-time delivery rate", "numerator": 1344, "denominator": 1962, "unit": ""}

Input: Line B: annual cost of goods sold $351840.00, average inventory value $212216.00. Compute inventory turns.
Reply:
{"kind": "inventory_turns", "metric": "inventory turns", "numerator": 351840, "denominator": 212216, "unit": ""}

Input: Dock 7: 1185 defective pieces out of 13567 inspected. Compute the defect percentage.
Reply:
{"kind": "defect", "metric": "defect percentage", "numerator": 1185, "denominator": 13567, "unit": "", "base": "inspected"}

Input: {"denominator": 83, "numerator": 73, "metric": "On\u2011time delivery rate", "unit": "turns"}
Reply:
{"kind": "given", "metric": "On\u2011time delivery rate", "numerator": 73, "denominator": 83, "unit": "turns"}

If render.py prints a `FIX:` line, correct the reply as it says and answer again.
