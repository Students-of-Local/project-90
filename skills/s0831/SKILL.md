---
name: s0831
description: Compare echocardiogram heart wall thickness and chamber size measurements to reference ranges and label each as normal, low, or high.
---

# Cardiology Measurement Comparison (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no markdown fences, no prose:

{"measurements": [{"name": "<name>", "value_mm": <number>, "low_mm": <number>, "high_mm": <number>, "status": "normal|low|high"}]}

## Steps

1. Find every measurement in the input. Each one has a name, a measured value in mm, and a reference range (low and high).
2. Copy the name exactly as written.
3. Copy value, low and high as plain numbers (no units in the number).
4. Compare: if value < low, status is "low". If value > high, status is "high". Otherwise status is "normal". Equal to a limit is "normal".
5. Keep measurements in the order they appear in the input.
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond name, value_mm, low_mm, high_mm, status.
- Do not treat a value equal to a limit as abnormal.
- Do not invent measurements that are not in the input.

## Examples

### Example 1
Input: Septum 11.2 mm (ref 6.0-10.0 mm). LV internal diameter 4.1 cm? No; LV diameter 45 mm (ref 37-56 mm).
Output:
{"measurements": [{"name": "septum", "value_mm": 11.2, "low_mm": 6.0, "high_mm": 10.0, "status": "high"}, {"name": "LV internal diameter", "value_mm": 45, "low_mm": 37, "high_mm": 56, "status": "normal"}]}
