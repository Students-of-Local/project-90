---
name: s0794
description: Document the performance, interpretation, and outcome of a single radiology procedure as a structured record.
---

# Radiology Procedure Documentation (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, in this order:

{"procedure_name": "...", "procedure_date": "YYYY-MM-DD", "radiologist": "...", "performance_status": "...", "interpretation": "...", "outcome": "..."}

No markdown fences. No extra prose.

## Steps

1. Read the procedure log entry.
2. Copy the procedure name exactly as written, keeping original capitalization.
3. Copy the procedure date as YYYY-MM-DD.
4. Copy the radiologist name exactly as written, including the `Dr.` prefix.
5. Set performance_status to one of: completed, partial, cancelled.
6. Set interpretation to one of: normal, abnormal, indeterminate.
7. Set outcome to one of: no complication, minor complication, major complication.
8. Check that every key is present and every enum value is exactly one of the allowed values.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names (keep `Dr. Anika Solberg`, not `dr. anika solberg`).
- Do not invent a value that is not stated in the log.
- Do not add keys beyond the six listed.

## Examples

### Example 1
Input: Procedure: Chest CT with contrast. Date 2026-03-14. Performed by Dr. Anika Solberg. The procedure was completed. Interpretation abnormal. Outcome: no complications.
Output:
{"procedure_name": "Chest CT with contrast", "procedure_date": "2026-03-14", "radiologist": "Dr. Anika Solberg", "performance_status": "completed", "interpretation": "abnormal", "outcome": "no complication"}

### Example 2
Input: Procedure: Lumbar MRI. Date 2026-01-02. Performed by Dr. Tomas Verreault. Procedure was cancelled before imaging. Interpretation indeterminate. Outcome: minor complication (mild patient discomfort).
Output:
{"procedure_name": "Lumbar MRI", "procedure_date": "2026-01-02", "radiologist": "Dr. Tomas Verreault", "performance_status": "cancelled", "interpretation": "indeterminate", "outcome": "minor complication"}
