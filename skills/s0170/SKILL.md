---
name: s0170
description: Produce a JSON summary report of operational or financial results against a stated objective.
---

# Operational Results Report (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, in this order:

{"objective": "...", "status": "...", "target_value": 0, "actual_value": 0, "variance": 0, "achievement_pct": 0, "summary": "..."}

No markdown fences. No extra prose.

## Steps

1. Copy the objective name exactly as written in the input into "objective".
2. Copy the target value into "target_value" as a number.
3. Copy the actual value into "actual_value" as a number.
4. Set "variance" = actual_value - target_value.
5. Set "achievement_pct" = actual_value / target_value * 100, rounded to 2 decimals.
6. Set "status": "met" if actual_value >= target_value; "partially_met" if actual_value >= 0.5 * target_value; otherwise "not_met".
7. Set "summary" to the exact sentence matching status: "Objective met.", "Objective partially met.", or "Objective not met."

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write numbers as strings.
- Do not add keys that are not listed.
- Do not compute achievement from variance.

## Examples

### Example 1
Input:
Objective: Recovery site readiness. Target: 40 sites. Actual: 36 sites.
Output:
{"objective": "Recovery site readiness", "status": "partially_met", "target_value": 40, "actual_value": 36, "variance": -4, "achievement_pct": 90.0, "summary": "Objective partially met."}
