---
name: s0813
description: Interpret a clinical or diagnostic test result against its reference range.
---

# Interpret Clinical or Diagnostic Test Results (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"test_name": "...", "measured_value": 0, "unit": "...", "category": "...", "interpretation": "..."}

- test_name: copy the test name exactly, with its original capitalization.
- measured_value: the number from the report, as a plain number.
- unit: copy the unit exactly as printed.
- category: one of `within`, `below`, `above`.
- interpretation: one of `normal`, `abnormal-low`, `abnormal-high`.

No markdown fences. No extra prose.

## Steps

1. Read the measured value and the reference range low and high limits.
2. If the value is less than the low limit, category is `below` and interpretation is `abnormal-low`.
3. If the value is greater than the high limit, category is `above` and interpretation is `abnormal-high`.
4. Otherwise (the value is between the limits, inclusive), category is `within` and interpretation is `normal`.
5. A value equal to a limit is `within`, not `below` or `above`.
6. Check the JSON keys and types before answering.

## Traps (Do Not Do These)

- Do not label a value equal to a limit as abnormal.
- Do not change the capitalization of the test name.
- Do not remove or add digits when copying numbers.
- Do not output anything except the JSON object.

## Examples

### Example 1
Input: Serum Potassium 5.9 mmol/L, reference range 3.5-5.1.
Output:
{"test_name": "Serum Potassium", "measured_value": 5.9, "unit": "mmol/L", "category": "above", "interpretation": "abnormal-high"}

### Example 2
Input: Hemoglobin A1c 5.6 %, reference range 4.0-5.6.
Output:
{"test_name": "Hemoglobin A1c", "measured_value": 5.6, "unit": "%", "category": "within", "interpretation": "normal"}
