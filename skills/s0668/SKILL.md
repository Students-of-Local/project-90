---
name: s0668
description: Maintain postsecondary student attendance, grades and required-record status from a records extract.
---

# Maintain Student Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

{"course": "<course title>", "students": [{"name": "<name>", "attendance_percent": <number>, "grade_percent": <number>, "record_status": "<status>"}]}

## Steps

1. Copy the course title exactly as written.
2. For each student, copy the name exactly with its original capitalization.
3. attendance_percent = sessions_attended / sessions_held * 100, rounded to 1 decimal place.
4. grade_percent = grade_points / grade_max * 100, rounded to 1 decimal place.
5. record_status is copied from the input status: complete, missing_grades, or missing_attendance.
6. Keep the students in input order. Do not drop any student.

## Traps (Do Not Do These)

- Do not change the capitalization of any name.
- Do not write numbers as strings.
- Do not invent a status; copy it from the input.
- Do not round the percentages to whole numbers.

## Examples

### Example 1
Input: course Public Speaking Practicum; Ilse Varona attended 18 of 20 sessions, 172.5 of 200 points, status complete.
Output:
{"course": "Public Speaking Practicum", "students": [{"name": "Ilse Varona", "attendance_percent": 90.0, "grade_percent": 86.2, "record_status": "complete"}]}

### Example 2
Input: Tobin Ashgrove attended 15 of 20 sessions, 0 of 200 points, status missing_grades.
Output:
{"course": "Public Speaking Practicum", "students": [{"name": "Tobin Ashgrove", "attendance_percent": 75.0, "grade_percent": 0.0, "record_status": "missing_grades"}]}
