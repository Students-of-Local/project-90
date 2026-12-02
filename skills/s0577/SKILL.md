---
name: s0577
description: Deliver a requested hydrologic data subset as a structured record for a customer.
---

# Hydrologic Data Delivery (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no prose, no markdown fences:

{"station_id": "...", "parameter": "...", "period_start": "YYYY-MM-DD", "period_end": "YYYY-MM-DD", "unit": "...", "record_count": 0, "mean_value": 0.0, "recipient_category": "..."}

## Steps

1. Find the station identifier in the request.
2. Find the requested parameter and map it to one of: stage, discharge, precipitation, water_temperature.
3. Find the unit and map it to one of: ft, cfs, in, degC.
4. Find the period start and end dates. Write them as YYYY-MM-DD.
5. Count the readings in the period and write the count as record_count.
6. Compute mean_value as the arithmetic mean of the readings, rounded to 2 decimals.
7. Find the customer category and map it to one of: contractor, government, public.
8. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the eight listed.
- Do not write dates in any form other than YYYY-MM-DD.
- Do not round mean_value to more than 2 decimals.

## Examples

### Example 1
Input: Contractor requests stage data for station HX-114 from 2026-02-01 to 2026-02-03 in ft. Readings: 4.2, 4.5, 4.1.
Output:
{"station_id": "HX-114", "parameter": "stage", "period_start": "2026-02-01", "period_end": "2026-02-03", "unit": "ft", "record_count": 3, "mean_value": 4.27, "recipient_category": "contractor"}
