---
name: s0350
description: Produce a structured monthly network report summary from stated device, uptime and incident figures.
---

# Run Monthly Network Reports (Project 90, <= 3B Tier)

## Output Format

Reply with one JSON object only, no markdown fences, no prose. Keys in this order:

{"period": "<reporting month exactly as stated>", "total_devices": <integer>, "devices_up": <integer>, "uptime_percent": <number>, "incident_count": <integer>, "status": "<healthy|degraded|critical>"}

## Steps

1. Find the reporting month in the input. Copy it exactly.
2. Find the total number of monitored devices. Write it as an integer.
3. Find how many devices were up for the full period. Write it as an integer.
4. Find the uptime percentage. Write the number only, no % sign.
5. Find the incident count. Write it as an integer.
6. Find the overall health level. Use exactly one of: healthy, degraded, critical.
7. Check that all six keys are present and no others.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed above.
- Do not write numbers as strings.
- Do not write the % sign in uptime_percent.
- Do not invent a health level if none is stated.

## Examples

### Example 1
Input:
Report for March 2024. Monitored devices: 40. Devices up all period: 38. Uptime was 99.5%. Recorded incidents: 3. Overall status: degraded.
Output:
{"period": "March 2024", "total_devices": 40, "devices_up": 38, "uptime_percent": 99.5, "incident_count": 3, "status": "degraded"}
