---
name: s1468
description: Maintain a truck driver's duty-status log and vehicle service/repair status from shift records, under federal hours-of-service rules.
---

# Maintain Driver Hours Log and Vehicle Service Status (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"driver": "<name>", "vehicle_unit": "<unit>", "duty_log": [ {"date": "YYYY-MM-DD", "driving_hours": <number>, "on_duty_not_driving_hours": <number>, "off_duty_hours": <number>, "limit_status": "within_limits|at_limit|limit_exceeded"} ], "service_status": {"status": "serviceable|repair_pending|out_of_service", "last_service_date": "YYYY-MM-DD", "open_defects": <integer>}}

## Steps

1. Copy the driver name and unit identifier exactly, with original capitalization.
2. For each day in the record, convert minutes to hours: hours = minutes / 60, keep decimals (e.g. 620 minutes = 10.33).
3. Do not drop any digit when reading numbers. 1,200 becomes 1200.
4. Compare driving hours with the daily driving limit:
   - driving_hours < limit: limit_status = within_limits
   - driving_hours == limit exactly: limit_status = at_limit
   - driving_hours > limit: limit_status = limit_exceeded
5. Copy the service state from the record. Count open defects as the integer count given.
6. Use the last service date from the record, as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not call a day "within_limits" when driving equals the limit; that is at_limit.
- Do not round minutes to whole hours before converting.
- Do not invent days that are not in the record.

## Examples

### Example 1
Input: Driver Marisol Quintero, unit Unit TR-44, 2026-03-02 driving 620 minutes, limit 11 hours.
Output: {"driver": "Marisol Quintero", "vehicle_unit": "Unit TR-44", "duty_log": [{"date": "2026-03-02", "driving_hours": 10.33, "on_duty_not_driving_hours": 1.42, "off_duty_hours": 12.25, "limit_status": "within_limits"}], "service_status": {"status": "repair_pending", "last_service_date": "2026-02-27", "open_defects": 1}}
