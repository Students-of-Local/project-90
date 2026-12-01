---
name: s0059
description: Summarize a water use, demand, or quality monitoring report for one area into structured JSON.
---

# Water Monitoring Summary (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with these keys, in this order:

{"area": "<area name>", "measure": "<water_use|demand|quality>", "reading": <number>, "status": "<within_threshold|above_threshold|below_threshold>", "report_date": "<YYYY-MM-DD>"}

No markdown fences. No extra prose.

## Steps

1. Find the area name in the report. Copy it exactly.
2. Find the measured quantity. Use "water_use" for water use or usage, "demand" for demand, and "quality" for quality.
3. Find the reading value. Copy the number as written.
4. Find the threshold value.
5. Compare: if reading is greater than threshold, use "above_threshold". If reading is less than threshold, use "below_threshold". If equal, use "within_threshold".
6. Find the report date. Write it as YYYY-MM-DD.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed.
- Do not change the number or date format.

## Examples

### Example 1
Input: Area Northwood Reservoir. Quality reading 8.1, threshold 7.0. Reported on 2026-05-02.
Output: {"area": "Northwood Reservoir", "measure": "quality", "reading": 8.1, "status": "above_threshold", "report_date": "2026-05-02"}

### Example 2
Input: Area Valley Aquifer. Demand reading 120, threshold 120. Reported on 2026-01-09.
Output: {"area": "Valley Aquifer", "measure": "demand", "reading": 120, "status": "within_threshold", "report_date": "2026-01-09"}
