---
name: s0577
description: Locate requested hydrologic records for a customer and report the delivery summary.
---

# Hydrologic Data Delivery Lookup (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else (no markdown fences, no prose):

{"requester": "...", "request_type": "...", "station": "...", "period_start": "YYYY-MM-DD", "period_end": "YYYY-MM-DD", "record_count": 0, "total_volume": 0}

## Steps

1. Read the request. Copy the requester name exactly, with its original capitalization (e.g. `Harbor Supply Co`).
2. Decide request_type: `streamflow` if the text says streamflow or discharge; `precipitation` if it says precipitation or rainfall; `water_quality` if it says water quality or turbidity.
3. Copy the station identifier exactly (e.g. `GS-1182`).
4. Copy the period start and end dates in YYYY-MM-DD form.
5. Count the matching records listed in the period. Write record_count as a whole number.
6. Sum the measured values of those records. When removing thousands separators, keep every digit: `233,000` becomes `233000`.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not change capitalization of the requester or station.
- Do not drop digits when removing commas.
- Do not add keys that are not in the skeleton.
- Do not wrap the output in ``` fences.

## Examples

### Example 1
Input: Request from Harbor Supply Co for streamflow at station GS-1182, March 1 to March 31 2025. Matching records: 31 readings totaling 4520.5.
Output:
{"requester": "Harbor Supply Co", "request_type": "streamflow", "station": "GS-1182", "period_start": "2025-03-01", "period_end": "2025-03-31", "record_count": 31, "total_volume": 4520.5}
