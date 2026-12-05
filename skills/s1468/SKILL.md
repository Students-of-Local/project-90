---
name: s1468
description: Maintain a driver's working-hours log and vehicle service/repair status from duty records, following the stated hours limit.
---

# Maintain Logs of Working Hours and Vehicle Service Status (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no extra prose:

{"driver": "<driver name>", "vehicle": "<vehicle unit>", "period": "<period label>", "total_hours": <number>, "hours_status": "within" or "exceeds", "service_status": "current" or "due" or "overdue", "last_service_date": "<YYYY-MM-DD>"}

## Steps

1. Copy driver, vehicle and period exactly as written, with original capitalization.
2. Set total_hours to the stated on-duty hours (a plain number).
3. hours_status is "exceeds" only when total_hours is strictly greater than 60. Equal to 60 is "within". This differs from the everyday meaning of "within".
4. service_status is the category the record states: "current", "due", or "overdue".
5. last_service_date is copied as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in fences.
- Do not drop any digit when reading numbers.
- Do not change capitalization of names or unit labels.
- hours_status "within" does not mean merely close to the limit; equal to 60 is "within".

## Examples

### Example 1
Input: Driver Alvin Corrow, Unit 14, week of March 9, 58.5 on-duty hours, service due, last serviced 2026-01-20.
Output:
{"driver": "Alvin Corrow", "vehicle": "Unit 14", "period": "Week of March 9", "total_hours": 58.5, "hours_status": "within", "service_status": "due", "last_service_date": "2026-01-20"}

### Example 2
Input: Driver Mira Veldt, Unit 3, week of April 2, 61 on-duty hours, service overdue, last serviced 2025-11-02.
Output:
{"driver": "Mira Veldt", "vehicle": "Unit 3", "period": "Week of April 2", "total_hours": 61, "hours_status": "exceeds", "service_status": "overdue", "last_service_date": "2025-11-02"}
