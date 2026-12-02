---
name: s0831
description: Compare echocardiogram heart wall thickness and chamber size measurements to reference standards and list the abnormal ones.
---

# Echocardiogram Measurement Comparison (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else:

{"patient_label": "<label copied exactly>", "abnormalities": [{"name": "<structure name copied exactly>", "direction": "high" or "low"}]}

No markdown fences. No prose.

## Steps

1. Copy the patient label exactly, keeping original capitalization.
2. For each measurement in the input, take its value, its reference low limit and its reference high limit.
3. A measurement is abnormal only if value is strictly greater than the high limit (direction "high") or strictly less than the low limit (direction "low"). A value equal to a limit is NOT abnormal.
4. Copy the structure name exactly as written, keeping its original capitalization.
5. List abnormal measurements in the order they appear in the input. If none are abnormal, the list is empty.

## Traps (Do Not Do These)

- Do not call a value equal to a limit abnormal.
- Do not change capitalization of names or the patient label.
- Do not add measurements that are not in the input.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Patient: Harbor View Clinic Case 4
Interventricular septum 1.4 cm (ref 0.6-1.1 cm)
Left ventricular end-diastolic diameter 4.8 cm (ref 3.9-5.3 cm)
Output:
{"patient_label": "Harbor View Clinic Case 4", "abnormalities": [{"name": "Interventricular septum", "direction": "high"}]}

### Example 2
Input:
Patient: Ridge Creek Study 9
Left atrial diameter 3.0 cm (ref 3.0-4.0 cm)
Output:
{"patient_label": "Ridge Creek Study 9", "abnormalities": []}
