---
name: s0577
description: Return requested hydrologic station records as structured JSON for a customer request.
---

# Hydrologic Data Request Lookup (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no markdown fences, no prose:

{"request_type": "...", "requester": "...", "records": [{"station_id": "...", "date": "...", "value": 0.0, "units": "..."}], "delivery_note": "..."}

## Steps

1. Identify the requester name exactly as written.
2. Identify the request type: streamflow, precipitation, groundwater, or water_quality.
3. List each station reading the input states, copying station_id, date, value and units exactly.
4. Set delivery_note to delivered when all requested records are present, partial when some are present, not_available when none are.
5. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent readings or stations not in the input.
- Do not convert units.

## Examples

### Example 1
Input: Ms. Alder requests streamflow for station ST-114 on 2024-03-02, 42.5 cfs. All records are available.
Output: {"request_type": "streamflow", "requester": "Ms. Alder", "records": [{"station_id": "ST-114", "date": "2024-03-02", "value": 42.5, "units": "cfs"}], "delivery_note": "delivered"}
