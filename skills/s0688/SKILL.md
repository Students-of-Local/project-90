---
name: s0688
description: Maintain a secondary career/technical student's record by extracting identifiers, enrollment status, and attendance rate into a structured JSON record.
---

# Maintain Student Records (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys in this order, and nothing else (no fences, no prose):

{"student_id": "...", "name": "...", "program": "...", "status": "...", "attendance_rate_percent": 0.0, "record_complete": true}

## Steps

1. Copy `student_id` exactly as written, including any prefix. Do not change its capitalization or characters.
2. Copy `name` exactly as written with its original capitalization. Do not add or remove titles.
3. Copy `program` exactly as written.
4. Set `status` by these exact rules:
   - "active" if the record says currently enrolled or active.
   - "withdrawn" if the record says withdrew or withdrawn.
   - "completed" if the record says completed or graduated.
5. Compute `attendance_rate_percent` = (days_possible - days_absent) / days_possible * 100, rounded to one decimal place. Remove thousands separators from numbers first: `1,200` becomes `1200`.
6. Set `record_complete` to true only if both student_id and term_start are present; otherwise false.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the case of names or identifiers.
- Do not write attendance_rate_percent as a string.
- A rate of 100 means no absences, not a missing value.

## Examples

### Example 1
Input: Student Mara Lindqvist, ID STU-40817, enrolled in Welding Technology, status currently enrolled, term started 2025-08-25. Attendance: 90 days possible, 7 absent.
Output:
{"student_id": "STU-40817", "name": "Mara Lindqvist", "program": "Welding Technology", "status": "active", "attendance_rate_percent": 92.2, "record_complete": true}

### Example 2
Input: Student Owen Brandt Jr, ID BR-1200, Automotive Systems, withdrew. Attendance: 1,200 days possible, 0 absent.
Output:
{"student_id": "BR-1200", "name": "Owen Brandt Jr", "program": "Automotive Systems", "status": "withdrawn", "attendance_rate_percent": 100.0, "record_complete": false}
