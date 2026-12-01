---
name: s0668
description: Summarize one postsecondary student's attendance and compute a final grade as a JSON record.
---

# Maintain Student Attendance and Grades (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"student": "<name>", "course": "<course>", "attendance": {"sessions_held": <int>, "sessions_attended": <int>, "attendance_rate_percent": <number>}, "final_grade": <number>}

## Steps

1. Copy the student name and course name exactly from the input.
2. Read sessions held and sessions attended as integers.
3. attendance_rate_percent = sessions_attended / sessions_held * 100, rounded to 2 decimals.
4. final_grade = 0.4 * assignment_score + 0.6 * exam_score, rounded to 2 decimals.
5. Check the JSON is valid and has exactly the keys shown.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not use a fraction (0.9) where a percent (90) is required.
- Do not weight the components in any other ratio than 0.4 / 0.6.

## Examples

### Example 1
Input: Student Lee Morgan in Statistics 110 held 10 sessions and attended 9. Assignment score 80, exam score 70.
Output:
{"student": "Lee Morgan", "course": "Statistics 110", "attendance": {"sessions_held": 10, "sessions_attended": 9, "attendance_rate_percent": 90.0}, "final_grade": 74.0}
