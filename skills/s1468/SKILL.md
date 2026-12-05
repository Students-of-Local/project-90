---
name: s1468
description: Maintain a heavy-truck driver's daily hours log and vehicle service/repair status from raw duty and service records under regulatory limits.
---

# Heavy Truck Driver Log Maintenance (Project 90, <= 3B Tier)

## Output Format

Return only JSON. No markdown fences. Exact skeleton:

{
  "log_date": "YYYY-MM-DD",
  "total_driving_hours": 0.0,
  "total_on_duty_hours": 0.0,
  "total_off_duty_hours": 0.0,
  "cycle_hours_after": 0.0,
  "hours_compliant": "compliant",
  "violation_codes": ["none"],
  "service_statuses": [
    {"service_type": "oil_change", "status": "ok", "miles_until_due": 0, "days_until_due": 0}
  ],
  "service_compliant": "compliant"
}

## Steps

1. Copy `log_date` exactly from the input.
2. For each duty event, duration hours = (end - start). Sum by `duty_status`.
3. `total_driving_hours` = sum of `driving`.
4. `total_on_duty_hours` = `driving` + `on_duty_not_driving`.
5. `total_off_duty_hours` = `off_duty` + `sleeper`.
6. `cycle_hours_after` = `cycle_hours_used_before` + `total_on_duty_hours`.
7. Add a violation code when a limit is exceeded or under-met; otherwise use `["none"]`.
8. For each service record in input order:
   - `miles_remaining` = `interval_miles` - (`current_odometer` - `last_service_odometer`).
   - `days_remaining` = `interval_days` - (`current_date` - `last_service_date`).days.
   - `overdue` if either remaining is below 0.
   - `due_soon` if either remaining is at most 500 miles or at most 7 days.
   - otherwise `ok`.
   - `miles_until_due` = max(0, miles_remaining); `days_until_due` = max(0, days_remaining).
9. `service_compliant` is `noncompliant` if any status is `overdue`; else `compliant`.
10. Round hour totals to 1 decimal. Output JSON only.

## Traps

- Do not copy names, IDs, or numbers from examples.
- Do not filter or reorder service records.
- `due_soon` means at most 500 miles or at most 7 days, not merely close.
- Do not wrap output in fences.

## Examples

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
{"driver_name":"Marisol Quintero","log_date":"2026-03-14","vehicle_unit":"Unit 214","regulations":{"max_driving_hours":11,"max_on_duty_hours":14,"min_off_duty_hours":10,"cycle_limit_hours":60,"cycle_hours_used_before":20},"duty_events":[{"start":"2026-03-14T00:00:00Z","end":"2026-03-14T02:00:00Z","duty_status":"off_duty"},{"start":"2026-03-14T02:00:00Z","end":"2026-03-14T04:30:00Z","duty_status":"driving"},{"start":"2026-03-14T04:30:00Z","end":"2026-03-14T05:00:00Z","duty_status":"on_duty_not_driving"},{"start":"2026-03-14T05:00:00Z","end":"2026-03-14T07:00:00Z","duty_status":"off_duty"},{"start":"2026-03-14T07:00:00Z","end":"2026-03-14T09:00:00Z","duty_status":"driving"},{"start":"2026-03-14T09:00:00Z","end":"2026-03-14T10:00:00Z","duty_status":"on_duty_not_driving"},{"start":"2026-03-14T10:00:00Z","end":"2026-03-14T20:00:00Z","duty_status":"off_duty"}],"service_records":[{"service_type":"oil_change","last_service_odometer":100000,"interval_miles":25000,"current_odometer":110000,"last_service_date":"2026-01-01","interval_days":180,"current_date":"2026-03-14"},{"service_type":"tire_rotation","last_service_odometer":110000,"interval_miles":10000,"current_odometer":118000,"last_service_date":"2026-02-01","interval_days":90,"current_date":"2026-03-14"},{"service_type":"brake_inspection","last_service_odometer":90000,"interval_miles":30000,"current_odometer":121000,"last_service_date":"2025-11-01","interval_days":120,"current_date":"2026-03-14"}]}

Output:
{"log_date":"2026-03-14","total_driving_hours":4.5,"total_on_duty_hours":6.0,"total_off_duty_hours":14.0,"cycle_hours_after":26.0,"hours_compliant":"compliant","violation_codes":["none"],"service_statuses":[{"service_type":"oil_change","status":"ok","miles_until_due":15000,"days_until_due":108},{"service_type":"tire_rotation","status":"ok","miles_until_due":2000,"days_until_due":49},{"service_type":"brake_inspection","status":"overdue","miles_until_due":0,"days_until_due":0}],"service_compliant":"noncompliant"}
