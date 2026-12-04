---
name: s0350
description: Produce a monthly network report with availability, target status, incident rate and bandwidth utilization from a network log summary.
---

# Run Monthly Network Reports (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no fences, no prose:

{"site": "<site>", "month": "<YYYY-MM>", "availability_percent": <number>, "meets_target": "yes" or "no", "incident_rate_per_100_devices": <number>, "bandwidth_utilization_percent": <number>}

## Steps

1. Copy the site name exactly, with its original capitalization, for example `Harbor Supply Co`.
2. Copy the month as YYYY-MM.
3. Compute total device-hours = devices_total x hours_in_month.
4. availability_percent = (1 - devices_down_hours / total device-hours) x 100. Give the result to 2 decimal places.
5. meets_target is "yes" only when availability_percent is greater than or equal to the uptime target. Otherwise "no". Note: "yes" requires equality or more; a value just under the target is "no".
6. incident_rate_per_100_devices = incidents / devices_total x 100, to 2 decimal places.
7. bandwidth_utilization_percent = bandwidth_peak_mbps / bandwidth_capacity_mbps x 100, to 2 decimal places.
8. Check that the JSON has exactly the six keys above.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not lowercase or shorten the site name.
- Do not treat "meets target" as strictly greater; equality is "yes".
- Do not remove digits when reading numbers with commas: 233,000 becomes 233000.

## Examples

### Example 1
Input: Site: Harbor Supply Co. Month 2026-02. 40 devices, 12.0 device-hours down, target 99.5%, 3 incidents, 672 hours in the month, peak 850.0 Mbps of 1000.0 Mbps capacity.
Output:
{"site": "Harbor Supply Co", "month": "2026-02", "availability_percent": 99.97, "meets_target": "yes", "incident_rate_per_100_devices": 7.5, "bandwidth_utilization_percent": 85.0}
