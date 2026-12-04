---
name: s0668
description: Maintain a postsecondary course's attendance records and grades into a per-student record summary.
---

# Maintain Student Attendance Records and Grades (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no prose:

{"course": "<course>", "term": "<term>", "students": [ {per-student object}, ... ]}

Per-student object keys, in this order: student_id, name, sessions_held, sessions_attended, attendance_rate, letter_grade, grade_points, record_status.

## Steps

1. Copy `course`, `term`, `student_id`, `name` exactly as written, keeping original capitalization and spacing (e.g. `Harbor Supply Co`).
2. Copy `sessions_held` and `sessions_attended` as integers. `sessions_excused` is NOT attended and NOT missed; it is excluded from the attendance rate denominator.
3. attendance_rate = sessions_attended / (sessions_held - sessions_excused) * 100, rounded to two decimals. If the denominator is 0, use 0.0.
4. letter_grade from final_mark using these exact rules (a mark is on the boundary only when it equals the threshold):
   - >= 93 -> A ; >= 90 -> A- ; >= 87 -> B+ ; >= 83 -> B ; >= 80 -> B- ; >= 77 -> C+ ; >= 73 -> C ; >= 70 -> C- ; >= 60 -> D ; else F.
   - If withdrew is yes, letter_grade is W regardless of the mark.
5. grade_points from letter_grade: A 4.0, A- 3.7, B+ 3.3, B 3.0, B- 2.7, C+ 2.3, C 2.0, C- 1.7, D 1.0, F 0.0, W 0.0, INC 0.0.
6. record_status: "withdrawn" if withdrew is yes; "complete" if final_mark is present; else "incomplete".
7. Keep students in the order they appear in the input. Do not drop or merge any student.

## Traps (Do Not Do These)

- Do not count excused sessions as missed or attended.
- Do not treat a mark of exactly 90 as below A-; a mark equal to a threshold takes the higher grade.
- Do not use the everyday meaning of "within"; the rule above is exact.
- Do not remove thousands separators incorrectly: keep every digit.
- Do not wrap output in ``` fences or add commentary.

## Examples

### Example 1
Input: course COMM 210 Public Speaking, term Fall 2025. Student S-40718 Harbor Supply Co held 20, attended 18, excused 1, mark 84.50, not withdrawn.
Output:
{"course": "COMM 210 Public Speaking", "term": "Fall 2025", "students": [{"student_id": "S-40718", "name": "Harbor Supply Co", "sessions_held": 20, "sessions_attended": 18, "attendance_rate": 94.74, "letter_grade": "B", "grade_points": 3.0, "record_status": "complete"}]}

### Example 2
Input: student S-40719 Maren Quill held 20, attended 12, excused 0, mark 58.00, withdrew yes.
Output entry: {"student_id": "S-40719", "name": "Maren Quill", "sessions_held": 20, "sessions_attended": 12, "attendance_rate": 60.0, "letter_grade": "W", "grade_points": 0.0, "record_status": "withdrawn"}
