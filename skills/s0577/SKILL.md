---
name: s0577
description: Locate hydrologic records matching a customer request and report a delivery summary as JSON.
---

# Hydrologic Data Request Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"customer": "...", "station": "...", "request_type": "...", "record_count": N, "mean_value": X}

No markdown fences, no extra prose.

## Steps

1. Copy the customer name exactly, with original capitalization (for example `Harbor Supply Co`).
2. Copy the station identifier exactly.
3. Set request_type to one of: streamflow, precipitation, groundwater. Use streamflow for discharge requests, precipitation for rainfall requests, groundwater for well-level requests.
4. Count the matching records as record_count.
5. Compute mean_value as the average of the record values, rounded to two decimal places.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not add fields not listed in Output Format.
- Do not change capitalization of the customer name.

## Examples

### Example 1
Input: Customer Harbor Supply Co requests streamflow for station ST-4421. Records: 2026-03-01 value 12.5; 2026-03-02 value 13.25.
Output:
{"customer": "Harbor Supply Co", "station": "ST-4421", "request_type": "streamflow", "record_count": 2, "mean_value": 12.88}
