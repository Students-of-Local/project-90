---
name: s0644
description: Maintain student attendance records, grades, and other required records from a registrar extract.
---

# Maintain Student Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `course_code`, `term`, `students`, `missing_records`. No markdown fences, no prose.

## Steps

1. Copy `course_code` and `term` exactly as written in the input, with original capitalization.
2. For each student, copy the name exactly as written, character for character, including capitalization.
3. attendance_rate_percent = sessions_attended / sessions_held * 100, rounded to 2 decimals. Use the literal counts from the input.
4. grade_percent = grade_points / grade_weight * 100, rounded to 2 decimals.
5. For each student, missing_records = required_records minus the student's records_on_file, in the order the required list gives.
6. missing_records at top level = the required records that appear for no student in the input (none on file anywhere), in required-list order.
7. Check: numbers are plain (no thousands separators, drop commas: `1,200` becomes `1200`); every digit is kept.

## Traps

- Do not wrap output in fences.
- Do not change name capitalization (write `Devon Area Quist`, not `Devon area quist`).
- Percentages are 0 to 100, not fractions.
- Do not invent students or records.

## Examples

Input: course `GEO 210`, term `Fall 2025`. Student `Mara Ostrovsky`: attended 21 of 24 sessions, grade points 172.5 of 200, records attendance log and grade sheet. Required: attendance log, grade sheet, enrollment form, advising note.

Output:
{"course_code": "GEO 210", "term": "Fall 2025", "students": [{"name": "Mara Ostrovsky", "attendance_rate_percent": 87.5, "grade_percent": 86.25, "missing_records": ["enrollment_form", "advising_note"]}], "missing_records": []}
