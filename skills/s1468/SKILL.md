---
name: s1468
description: Produce a driver working-hours and vehicle service/repair status log summary from logged records.
---

# Maintain Working-Hours and Vehicle Service Logs (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with these keys in order: driver, vehicle, period_start, period_end, on_duty_hours, driving_hours, service_log.
No markdown fences, no prose.

## Steps

1. Copy the driver name and vehicle identifier exactly, keeping original capitalization.
2. Copy period_start and period_end as YYYY-MM-DD.
3. Convert total on-duty minutes to hours: divide by 60, keep up to 2 decimals.
4. Convert total driving minutes to hours the same way.
5. For each service event in input order, output date (YYYY-MM-DD), kind, and status.
6. kind is one of: inspection, repair, preventive_maintenance. Use the cue words listed in the input.
7. status is open or closed. An entry marked pending or not yet complete is open.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or identifiers.
- Do not drop service events, and do not reorder them.
- Do not invent fields not listed above.

## Examples

### Example 1
Input: Driver Alex Morrow, unit TRK-220, period 2026-03-02 to 2026-03-06. On-duty 2340 min, driving 1820 min. Preventive maintenance on 2026-03-03 completed. Repair on 2026-03-05 still pending.
Output:
{"driver": "Alex Morrow", "vehicle": "TRK-220", "period_start": "2026-03-02", "period_end": "2026-03-06", "on_duty_hours": 39.0, "driving_hours": 30.33, "service_log": [{"date": "2026-03-03", "kind": "preventive_maintenance", "status": "closed"}, {"date": "2026-03-05", "kind": "repair", "status": "open"}]}
