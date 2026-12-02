# Rate, Percentage and Average Metrics (Project 90, <= 3B Tier)

Compute reporting metrics (on-time delivery, fulfillment rate, inventory turns, defect percentage, or average defects per unit) using exact formulas rounded to 2 decimal places.

## Output Format

Return ONLY a raw JSON object with no markdown fences, commentary, or extra keys:

```json
{
  "metric_id": "<metric_id>",
  "metric_type": "<metric_type>",
  "metric_value": 0.00,
  "unit": "<percent|turns|defects_per_unit>"
}
```

## Metric Rules & Units

1. `on_time_delivery_rate`: `(numerator / denominator) * 100`, unit is `"percent"`.
2. `order_fulfillment_rate`: `(numerator / denominator) * 100`, unit is `"percent"`.
3. `inventory_turns`: `numerator / denominator`, unit is `"turns"`.
4. `defect_percentage`: `(numerator / denominator) * 100`, unit is `"percent"`.
5. `average_defects_per_unit`: `numerator / denominator`, unit is `"defects_per_unit"`.
6. Round `metric_value` to 2 decimal places using standard half-up rounding (e.g. `round(val, 2)`).

## Traps

- Do not wrap output in ``` fences.
- Do not add extra keys or comments.
- Match `metric_id` and `metric_type` exactly as given.
- Use the exact required unit string: `percent`, `turns`, or `defects_per_unit`.

## Examples

### Example 1 (Task 15902 - Delivery / Fulfillment / Turns)
Input:
Metric ID: M-101
Metric: on-time delivery rate
Numerator: 475 on-time orders
Denominator: 500 total orders

Output:
{"metric_id": "M-101", "metric_type": "on_time_delivery_rate", "metric_value": 95.0, "unit": "percent"}

### Example 2 (Task 20303 - Defect Percentage / Average)
Input:
Metric ID: M-201
Metric: defect percentage
Numerator: 15 defective parts
Denominator: 600 inspected parts

Output:
{"metric_id": "M-201", "metric_type": "defect_percentage", "metric_value": 2.5, "unit": "percent"}
