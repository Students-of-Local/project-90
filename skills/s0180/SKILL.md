---
name: s0180
description: Compute quality metric values (complaint rate, on-time inspection percent, deviation count) from a quality tracking register and report status against target.
---

# Develop or Track Quality Metrics (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with a key "metrics" holding an array of three objects, in this order: complaint_rate, on_time_inspection_percent, deviation_count. Each object has keys metric_name, value, status. No markdown fences, no prose.

## Steps

1. Read the register. Copy names exactly as written.
2. complaint_rate value = complaints / units_shipped * 1000. Round to 2 decimals. Status meets_target if value <= complaint_target_per_1000, else below_target.
3. on_time_inspection_percent value = inspections_on_time / inspections_total * 100. Round to 1 decimal. Status meets_target if value >= on_time_target_percent, else below_target.
4. deviation_count value = deviations (integer). Status meets_target if deviations <= deviation_target, else below_target.
5. Remove thousands separators: 12,000 becomes 12000 (keep every digit).

## Traps

- Do not wrap output in code fences.
- A value equal to its limit meets target for the complaint and deviation rules.
- Keep the percent value as a number, without a percent sign.

## Example

Input: units_shipped 12000, complaints 18, complaint target 2.0 per 1000; inspections 37 of 40 on time, target 95%; deviations 2, target 3.
Output:
{"metrics":[{"metric_name":"complaint_rate","value":1.5,"status":"meets_target"},{"metric_name":"on_time_inspection_percent","value":92.5,"status":"below_target"},{"metric_name":"deviation_count","value":2,"status":"meets_target"}]}
