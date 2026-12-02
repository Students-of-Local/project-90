---
name: s0668
description: Maintain student attendance records and course grades from a section roster extract, producing per-student attendance rate, letter grade and record status.
---

# Maintain Student Attendance and Grade Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no markdown fences, no prose:

{"course": "<course exactly as on roster>", "records": [{"name": "<student name>", "attendance_rate": <number>, "letter_grade": "<A|B|C|D|F|none>", "record_status": "<complete|missing_grade|missing_attendance>"}]}

## Steps

1. Copy the course line exactly, keeping original capitalization.
2. For each student in roster order, copy the name exactly, keeping original capitalization.
3. attendance_rate = sessions_attended / sessions_held * 100, rounded to 1 decimal place. Keep the full number of digits; do not drop digits when removing commas.
4. letter_grade: use the grade cutoffs. A if percent >= A cutoff; else B if >= B cutoff; else C if >= C cutoff; else D if >= D cutoff; else F. If the record_status is missing_grade, letter_grade is "none".
5. record_status: copy the status cue from the roster (complete, missing_grade, or missing_attendance).
6. Remove thousands separators by keeping every digit: 233,000 becomes 233000.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or the course line.
- Do not assign a letter grade to a student whose record_status is missing_grade.
- Do not drop digits when removing commas.
- The rate uses sessions attended over sessions held, not over the cutoff.

## Examples

### Example 1
Input: Course COMM 201 Public Speaking. Cutoffs A 90, B 80, C 70, D 60. Harbor Supply Co attended 21 of 24 sessions, course percent 86.5, record complete. Ruth Okafor attended 18 of 24, course percent 71.0, grade not entered.
Output:
{"course": "COMM 201 Public Speaking", "records": [{"name": "Harbor Supply Co", "attendance_rate": 87.5, "letter_grade": "B", "record_status": "complete"}, {"name": "Ruth Okafor", "attendance_rate": 75.0, "letter_grade": "none", "record_status": "missing_grade"}]}
