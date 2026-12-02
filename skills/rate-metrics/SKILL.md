# Rate, Percentage and Average Metrics

For each case, copy the numbers from the input into a JSON object. Do NOT compute the metric yourself; a script does the arithmetic.

## Output Format

Return ONLY a raw JSON object, no fences, no commentary:

```json
{"metric_id": "<copied exactly>", "metric_type": "<one of the five types>", "numerator": 0, "denominator": 0}
```

## Steps

1. Copy `metric_id` exactly as written in the input.
2. Pick `metric_type` from this list, matching the metric named in the input:
   - `on_time_delivery_rate`: on-time delivery, OTD rate.
   - `order_fulfillment_rate`: fill rate, order fulfillment rate.
   - `inventory_turns`: inventory turns or turnover. Numerator is cost of sales (COGS), denominator is average inventory.
   - `defect_percentage`: percent defective, defect percentage. Numerator is defective units, denominator is total inspected.
   - `average_defects_per_unit`: mean defects per unit. Numerator is total defects, denominator is units inspected.
3. For rate types (on-time, fulfillment, defect percentage), numerator is the successful/defective count and denominator is the total count.
4. Copy the two numbers as plain numbers without commas.

## Example

Input: Metric ID: M-101. On-time delivery rate: 475 on-time orders out of 500 total orders.

Output:
{"metric_id": "M-101", "metric_type": "on_time_delivery_rate", "numerator": 475, "denominator": 500}
