---
name: s0338
description: Summarise schedule and budget variance for a network architecture project status note as a JSON object.
---

# Project Schedule and Budget Summary (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order:

{"project": <string>, "schedule_variance_days": <integer>, "budget_variance": <number>, "cost_control_status": <one of within_budget, over_budget, under_budget>}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy the project name exactly as written in the note.
2. schedule_variance_days = actual_finish_day - planned_finish_day (integer, may be negative).
3. budget_variance = actual_cost - budget_total (may be negative).
4. If actual_cost > budget_total, cost_control_status is over_budget.
5. If actual_cost < budget_total, cost_control_status is under_budget.
6. If equal, cost_control_status is within_budget.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys not listed above.
- Do not swap planned and actual.

## Examples

### Example 1
Input: Project: Metro Core Upgrade. Planned finish day 30, actual finish day 28. Budget 90000, actual cost 88500.
Output: {"project": "Metro Core Upgrade", "schedule_variance_days": -2, "budget_variance": -1500, "cost_control_status": "under_budget"}
