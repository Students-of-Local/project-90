---
name: s0369
description: Assess the quality of one security control from its performance indicator, returning a JSON verdict.
---

# Assess Security Control Quality (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, with no markdown fences and no prose:

{"control": "<control name>", "indicator": "<indicator enum>", "measured_value": <number>, "target_value": <number>, "meets_target": <true or false>, "assessment": "<effective | needs_improvement | ineffective>"}

## Steps

1. Read the control name exactly as written in the input.
2. Identify the indicator: detection_rate, mean_time_to_respond_hours, patch_compliance_percent, or failed_login_rate_percent.
3. Copy the measured value and the target value as numbers.
4. Decide direction. If the input says higher is better, or at least, or minimum, then meets_target is measured >= target. If it says lower is better, at most, or maximum, then meets_target is measured <= target.
5. Set assessment: effective if meets_target is true and the gap is small or none; needs_improvement if meets_target is false but the measured value is within 10 percent of target; ineffective if meets_target is false and the gap is larger than 10 percent of target.
6. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in fences.
- Do not invert the direction of a lower-is-better indicator.
- Do not invent a control name or add fields.

## Examples

### Example 1
Input: Control Endpoint Malware Scanning has detection rate 92.5 percent against a target of at least 95.0 percent.
Output:
{"control": "Endpoint Malware Scanning", "indicator": "detection_rate", "measured_value": 92.5, "target_value": 95.0, "meets_target": false, "assessment": "needs_improvement"}

### Example 2
Input: Control Privileged Access Review has mean time to respond of 4.0 hours against a maximum of 6.0 hours.
Output:
{"control": "Privileged Access Review", "indicator": "mean_time_to_respond_hours", "measured_value": 4.0, "target_value": 6.0, "meets_target": true, "assessment": "effective"}
