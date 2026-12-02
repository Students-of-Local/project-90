---
name: s1363
description: Record one food-processing production data record (weights, units, product type, time and temperature) from a processing log.
---

# Record Food Processing Production Data (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, no fences, no prose:

{"machine": "...", "product_type": "...", "product_name": "...", "input_weight_kg": 0.0, "output_weight_kg": 0.0, "units_processed": 0, "start_time": "YYYY-MM-DDTHH:MM:00Z", "end_time": "YYYY-MM-DDTHH:MM:00Z", "processing_minutes": 0, "setpoint_temp_c": 0.0}

## Steps

1. Find the run's machine name, product name, and processing category (roasted, baked, or dried).
2. Copy the machine name and product name exactly, with their original capitalization.
3. product_type: roasting -> "roasted", baking -> "baked", drying -> "dried".
4. Read input weight and output weight in kilograms. Copy the numbers as written.
5. units_processed: the integer count of units processed.
6. start_time and end_time: take the HH:MM times and write them as the date-time form. Use the date given in the log; if none, use 2026-01-01.
7. processing_minutes: end minus start in minutes (end is always after start, same day).
8. setpoint_temp_c: the temperature setpoint as a number in Celsius.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of machine or product names.
- Do not remove the decimal point from weights or temperatures.
- Do not write times without seconds or without the Z.

## Examples

### Example 1
Input: Machine Drum Roaster 2 ran Almond Batch (roast), 120.5 kg in, 104.2 kg out, 14 units, 06:15 to 07:40, setpoint 160.0 C.
Output:
{"machine": "Drum Roaster 2", "product_type": "roasted", "product_name": "Almond Batch", "input_weight_kg": 120.5, "output_weight_kg": 104.2, "units_processed": 14, "start_time": "2026-01-01T06:15:00Z", "end_time": "2026-01-01T07:40:00Z", "processing_minutes": 85, "setpoint_temp_c": 160.0}

### Example 2
Input: Harbor Supply Co oven line, Corn Loaf baking run, 60.0 kg in, 55.5 kg out, 30 units, 13:00 to 13:45, 180.0 C.
Output:
{"machine": "Harbor Supply Co oven line", "product_type": "baked", "product_name": "Corn Loaf", "input_weight_kg": 60.0, "output_weight_kg": 55.5, "units_processed": 30, "start_time": "2026-01-01T13:00:00Z", "end_time": "2026-01-01T13:45:00Z", "processing_minutes": 45, "setpoint_temp_c": 180.0}
