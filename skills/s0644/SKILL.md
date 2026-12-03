---
name: s0644
description: Maintain a student's attendance rate, weighted course grade and record-completeness status from a roster extract.
---

# Maintain Student Attendance, Grades and Required Records (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"student": "...", "attendance_rate_percent": 0.0, "course_score_percent": 0.0, "letter_grade": "A", "record_status": "complete"}

No markdown fences. No prose.

## Steps

1. Copy the student name character for character, with its original capitalization, exactly as written in the input.
2. Attendance rate = sessions attended / sessions total * 100, rounded to one decimal place.
3. Course score: for each assessment compute score / max_score * 100, multiply by its weight_percent, add all weighted parts, then divide by the total weight. Round to one decimal place. Example: scores 18/20 (weight 20) and 72/100 (weight 80) give (90*20 + 72*80)/100 = 76.8.
4. Letter grade from the course score: A if >= 90, B if >= 80, C if >= 70, D if >= 60, otherwise F. The boundary belongs to the higher grade.
5. Record status: "complete" only when record_fields_present equals record_fields_required; otherwise "incomplete".
6. Keep every digit when you read numbers. A value written as 1,200 is 1200.

## Traps (Do Not Do These)

- Do not change the capitalization of the student name.
- Do not round before the weighted sum; round only the final course score.
- Do not mark a record complete while any required field is missing.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input: Student Ilona Varga; 26 of 30 sessions attended; assessments Map quiz 18/20 weight 20, Climate essay 41/50 weight 30, Final exam 72/100 weight 50; 7 of 8 required record fields present.
Output:
{"student": "Ilona Varga", "attendance_rate_percent": 86.7, "course_score_percent": 73.7, "letter_grade": "C", "record_status": "incomplete"}

### Example 2
Input: Student Harbor Supply Co; 30 of 30 sessions attended; Lab report 45/50 weight 40, Final exam 88/100 weight 60; 8 of 8 required record fields present.
Output:
{"student": "Harbor Supply Co", "attendance_rate_percent": 100.0, "course_score_percent": 80.8, "letter_grade": "B", "record_status": "complete"}
