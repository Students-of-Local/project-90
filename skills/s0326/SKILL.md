---
name: s0326
description: Compute on-time completion rate, open query count and SOP compliance status from a clinical data management monitoring report.
---

# Clinical Data Management Productivity and Quality Monitoring (Project 90)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:
{"study": ..., "items_completed": ..., "items_total": ..., "on_time_rate_pct": ..., "queries_open": ..., "quality_status": ..., "productivity_status": ...}

## Steps

1. Copy the study name exactly, keeping original capitalization.
2. items_total: count of work items listed. items_completed: count of items marked completed.
3. on_time_rate_pct = 100 * on-time completed items / completed items, rounded to 1 decimal. On-time means finished on or before the due date.
4. queries_open: copy the number of open data queries.
5. quality_status: copy from the quality review line, `compliant` or `non_compliant`.
6. productivity_status is `compliant` only when on_time_rate_pct is greater than or equal to the SOP on-time target; otherwise `non_compliant`.

## Traps

- Do not wrap output in ``` fences.
- Remove thousands separators but keep every digit.
- Do not invent fields.

## Example

Input: Study Harbor Trial HX-14. 40 items, 36 completed, 30 on time. SOP target 85%. 7 queries open. Quality review passed.
Output: {"study": "Harbor Trial HX-14", "items_completed": 36, "items_total": 40, "on_time_rate_pct": 83.3, "queries_open": 7, "quality_status": "compliant", "productivity_status": "non_compliant"}
