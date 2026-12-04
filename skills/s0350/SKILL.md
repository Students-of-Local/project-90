---
name: s0350
description: Produce the monthly network report (per-site uptime, incident counts by severity, peak link utilization) from a monitoring export.
---

# Run Monthly Network Reports (Project 90)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"report_month": "YYYY-MM-DD", "sites": [{"site": "...", "uptime_percent": 0.0}], "incidents_by_severity": {"critical": 0, "major": 0, "minor": 0}, "peak_link": "...", "peak_utilization_percent": 0.0}

## Steps

1. Read the report month from the export header. Write it as the first day of that month.
2. For each site in the uptime log, copy the site name exactly, with its original capitalization, and copy its uptime percent.
3. Count incident tickets by severity: Critical, Major, Minor. Count each ticket once.
4. Find the link with the highest utilization sample. Copy its name exactly and its peak percent.
5. Remove thousands separators from numbers but keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names: `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not round uptime; copy it as stated.
- A ticket with severity "Major (escalated)" counts as Major.

## Examples

### Example 1
Input: Export for 2026-02. Sites: Harbor Supply Co uptime 99.87%; Eastgate Depot uptime 98.4%. Tickets: 2 Critical, 5 Major, 11 Minor. Busiest link WAN-East-2 peaked at 91.6%.
Output: {"report_month": "2026-02-01", "sites": [{"site": "Harbor Supply Co", "uptime_percent": 99.87}, {"site": "Eastgate Depot", "uptime_percent": 98.4}], "incidents_by_severity": {"critical": 2, "major": 5, "minor": 11}, "peak_link": "WAN-East-2", "peak_utilization_percent": 91.6}
