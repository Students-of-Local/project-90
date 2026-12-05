---
name: s0551
description: Correct a raw remote sensing reading for skew and atmospheric variation errors and report each correction and the corrected value.
---

# Correct Raw Remote Sensing Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"sensor_id": "<sensor id, copied exactly>", "raw_value": <number>, "skew_correction": <number>, "atmospheric_correction": <number>, "corrected_value": <number>}

No markdown fences. No prose before or after the JSON.

## Steps

1. Read the input. Find the sensor identifier, the raw reading, the skew factor and the atmospheric factor.
2. Copy the sensor identifier exactly, with its original capitalization.
3. Set raw_value to the raw reading as a number.
4. skew_correction = raw_value * skew_factor. Round to 3 decimal places.
5. atmospheric_correction = raw_value * atmos_factor. Round to 3 decimal places.
6. corrected_value = raw_value - skew_correction - atmospheric_correction. Round to 3 decimal places.
7. Check that every number is a JSON number, not a string.

## Traps (Do Not Do These)

- Do not change the capitalization of the sensor identifier.
- Do not wrap output in ``` fences.
- Do not add keys that are not listed above.
- Keep every digit when a number has thousands separators: `1,200` becomes `1200`.

## Examples

### Example 1
Input: Sensor Ridge Array 7 recorded a raw reading of 120.0. The skew factor is 0.05 and the atmospheric factor is 0.02.
Output:
{"sensor_id": "Ridge Array 7", "raw_value": 120.0, "skew_correction": 6.0, "atmospheric_correction": 2.4, "corrected_value": 111.6}

### Example 2
Input: Harbor Station Co logged a raw value of 1,500. Skew factor 0.1, atmospheric factor 0.03.
Output:
{"sensor_id": "Harbor Station Co", "raw_value": 1500, "skew_correction": 150.0, "atmospheric_correction": 45.0, "corrected_value": 1305.0}
