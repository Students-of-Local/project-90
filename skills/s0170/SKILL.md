---
name: s0170
description: Produce a structured results report comparing actual operational and financial figures to each objective's target.
---

# Objective Results Report (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"report_period": "<period>", "objectives": [{"objective": "<name>", "target": <number>, "actual": <number>, "variance": <number>, "status": "achieved" or "missed"}], "overall_status": "all_achieved" or "partially_achieved" or "none_achieved"}

## Steps

1. Copy the report period label exactly as written, with its original capitalization.
2. For each objective in the packet, in input order, copy the objective name exactly, with its original capitalization. Do not add or remove words.
3. Read the target and actual values. Remove thousands separators (`233,000` becomes `233000`; keep every digit).
4. Compute variance = actual - target (keep the sign).
5. Set status by the direction rule:
   - `at_least` (higher is better): status is "achieved" only when actual >= target. Equal counts as achieved.
   - `at_most` (lower is better): status is "achieved" only when actual <= target. Equal counts as achieved.
   - Otherwise status is "missed".
6. Set overall_status: "all_achieved" if every objective is achieved, "none_achieved" if none is, otherwise "partially_achieved".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop an objective, even if it is missed.
- Do not change the capitalization of names or period labels.
- Do not treat "within" as strict: a value equal to the limit is achieved.
- Do not invent fields not listed in the output format.

## Examples

### Example 1
Input:
Period: FY2025 Q3
Recovery Drill Completion: target minimum 12, actual 10.
Backup Failure Rate: target maximum 2, actual 1.
Output:
{"report_period": "FY2025 Q3", "objectives": [{"objective": "Recovery Drill Completion", "target": 12, "actual": 10, "variance": -2, "status": "missed"}, {"objective": "Backup Failure Rate", "target": 2, "actual": 1, "variance": -1, "status": "achieved"}], "overall_status": "partially_achieved"}

### Example 2
Input:
Period: FY2026 Q1
Harbor Supply Co onboarding: target minimum 233000, actual 233000.
Output:
{"report_period": "FY2026 Q1", "objectives": [{"objective": "Harbor Supply Co onboarding", "target": 233000, "actual": 233000, "variance": 0, "status": "achieved"}], "overall_status": "all_achieved"}
