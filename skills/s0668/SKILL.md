---
name: s0668
description: Summarize per-student attendance rate and final letter grade from a course roster extract for the registrar.
---

# Maintain Student Attendance and Grade Records (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"course_code": "<course code>", "records": [{"student_id": "<id>", "attendance_rate": <number>, "final_grade": "<A|B|C|D|F>"}]}

## Steps

1. Copy course_code exactly from the input.
2. For each student in input order, copy student_id exactly.
3. attendance_rate = sessions_attended / sessions_held * 100, rounded to 1 decimal place.
4. final_grade from score_percent: 90 or more is A, 80 to under 90 is B, 70 to under 80 is C, 60 to under 70 is D, under 60 is F.
5. Check every record before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not use a fraction for attendance_rate; use a percent.
- Do not reorder students.
- Do not invent students or fields.

## Examples

### Example 1
Input: course COMM 210; student S-1001 attended 18 of 20 sessions, score 86.5.
Output:
{"course_code": "COMM 210", "records": [{"student_id": "S-1001", "attendance_rate": 90.0, "final_grade": "B"}]}
