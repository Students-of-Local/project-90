---
name: s0338
description: Monitor network architecture project schedules, budgets, and cost control variance metrics.
---

# Network Architecture Project Cost & Schedule Control

Compute cost and schedule control metrics (CV, SV, CPI, SPI, EAC) and variance status for network engineering projects.

## Output Format

Return ONLY a raw JSON object (no markdown fences, no explanation) with this structure:

{
  "project_name": "<project_name>",
  "planned_value": <float_or_int>,
  "earned_value": <float_or_int>,
  "actual_cost": <float_or_int>,
  "budget_at_completion": <float_or_int>,
  "cost_variance": <float_or_int>,
  "schedule_variance": <float_or_int>,
  "cost_performance_index": <float rounded to 2 decimals>,
  "schedule_performance_index": <float rounded to 2 decimals>,
  "estimate_at_completion": <float rounded to 2 decimals>,
  "cost_status": "under_budget" | "on_budget" | "over_budget",
  "schedule_status": "ahead_of_schedule" | "on_schedule" | "behind_schedule"
}

## Computation Rules

1. `cost_variance` (CV) = `earned_value` - `actual_cost` (keep exact, rounded to 2 decimals).
2. `schedule_variance` (SV) = `earned_value` - `planned_value` (keep exact, rounded to 2 decimals).
3. `cost_performance_index` (CPI) = round(`earned_value` / `actual_cost`, 2).
4. `schedule_performance_index` (SPI) = round(`earned_value` / `planned_value`, 2).
5. `estimate_at_completion` (EAC) = round(`budget_at_completion` / CPI, 2).
6. `cost_status`:
   - CV > 0 -> "under_budget"
   - CV == 0 -> "on_budget"
   - CV < 0 -> "over_budget"
7. `schedule_status`:
   - SV > 0 -> "ahead_of_schedule"
   - SV == 0 -> "on_schedule"
   - SV < 0 -> "behind_schedule"

## Example

Input:
Project: WAN Backbone Upgrade 2026
Budget at Completion (BAC): $120000.00
Planned Value (PV): $60000.00
Earned Value (EV): $65000.00
Actual Cost (AC): $50000.00

Calculations:
- CV = 65000 - 50000 = 15000.0
- SV = 65000 - 60000 = 5000.0
- CPI = 65000 / 50000 = 1.3
- SPI = 65000 / 60000 = 1.08
- EAC = 120000 / 1.3 = 92307.69
- Cost Status: under_budget
- Schedule Status: ahead_of_schedule

Output:
{
  "project_name": "WAN Backbone Upgrade 2026",
  "planned_value": 60000.0,
  "earned_value": 65000.0,
  "actual_cost": 50000.0,
  "budget_at_completion": 120000.0,
  "cost_variance": 15000.0,
  "schedule_variance": 5000.0,
  "cost_performance_index": 1.3,
  "schedule_performance_index": 1.08,
  "estimate_at_completion": 92307.69,
  "cost_status": "under_budget",
  "schedule_status": "ahead_of_schedule"
}
