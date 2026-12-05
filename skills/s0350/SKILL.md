---
name: s0350
description: Build the monthly network report (per-device availability, totals, status) from a monthly network log summary.
---

# Run Monthly Network Reports (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object. No markdown fences, no prose.

```
{"report_month": "YYYY-MM-01", "network_name": "<network name>", "devices": [{"device_name": "<name>", "availability_percent": <number>, "status": "stable|watch|degraded"}], "network_availability_percent": <number>, "total_outage_minutes": <integer>, "total_incidents": <integer>}
```

## Steps

1. Read the report month from the log header. Write it as the first day of that month: `2026-03` becomes `2026-03-01`.
2. Copy the network name character for character with its original capitalization, for example `Harbor Campus Network`.
3. For each device row, copy the device name exactly (for example `Core Router 1`, no bracketed ID).
4. Per-device availability = (minutes_in_month - outage_minutes) / minutes_in_month * 100. Round to 2 decimal places.
5. Device status: use the status note in the log. The label must be one of `stable`, `watch`, `degraded`. Map the log phrase `status: stable` or `no action` to `stable`, `monitor closely` to `watch`, `needs repair` or `escalated` to `degraded`.
6. total_outage_minutes = sum of outage minutes over all devices.
7. total_incidents = sum of incident counts over all devices.
8. network_availability_percent = (sum of minutes_in_month - total_outage_minutes) / (sum of minutes_in_month) * 100. Round to 2 decimal places.
9. When removing thousands separators, keep every digit: `44,640` becomes `44640`.

## Traps

- Do not wrap output in ``` fences.
- Do not drop capitalization from the network name.
- Do not average the device availabilities; weight by minutes.
- Do not invent devices or incidents that are not in the log.

## Example

Input log:
```
Monthly Network Log, March 2026
Network: Harbor Campus Network
Device: Core Router 1 | minutes: 44,640 | outage: 45 | incidents: 1 | status: stable
Device: Access Switch 4 | minutes: 44,640 | outage: 1,200 | incidents: 3 | status: needs repair
```

Output:
{"report_month": "2026-03-01", "network_name": "Harbor Campus Network", "devices": [{"device_name": "Core Router 1", "availability_percent": 99.9, "status": "stable"}, {"device_name": "Access Switch 4", "availability_percent": 97.31, "status": "degraded"}], "network_availability_percent": 98.61, "total_outage_minutes": 1245, "total_incidents": 4}
