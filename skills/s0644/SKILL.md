---
name: s0644
description: Turn a geography course gradebook export into a JSON class record (absences, attendance percent, weighted grade, letter grade, required record form).
---

# Gradebook and Attendance Record (Project 90, <= 3B Tier)

Input: a section gradebook export. It has a policy block (weights, letter cutoffs, absence limit) and one roster row per student (ID, name, attendance marks, midterm, final, lab average, status).
Output: ONE JSON object. No ``` fences, no text before or after.

## Output Format

{"course_code":"GEOG 210","students":[{"student_id":"S10482","name":"Okafor, Dana","absences":2,"attendance_pct":80.0,"weighted_score":88.2,"letter_grade":"B","required_record":"none"}],"enrolled_count":1,"flagged_count":0}

Keys of each student, in this order: student_id, name, absences, attendance_pct, weighted_score, letter_grade, required_record.
One student object per roster row, in the same order as the roster.

## Steps (do them for every student, in order)

1. Copy course_code, student_id and name character for character (keep capitals, commas, spaces: `Lindqvist, Maren`). Course code is only the code and number, like `GEOG 210`.
2. Attendance marks: one letter per class session. P present, L late, E excused, A absent.
   - absences = how many A letters. L and E are NOT absences.
   - sessions = how many letters in total.
   - attendance_pct = (sessions - absences) / sessions * 100, rounded to 1 decimal (half rounds up). Write 80.0 not 80.
3. Status column:
   - Enrolled (or ENR) = enrolled.
   - Withdrawn (or WD) = withdrawn.
   - Incomplete (or INC) = incomplete.
4. weighted_score (enrolled students only):
   midterm * midterm% / 100 + final * final% / 100 + lab average * lab% / 100.
   Round to 1 decimal, half rounds up (88.15 becomes 88.2). Keep every digit of each score.
   For withdrawn and incomplete students ignore their scores and write weighted_score 0.
5. letter_grade:
   - withdrawn -> W. incomplete -> I.
   - enrolled: use the ROUNDED weighted_score. A if >= A cutoff, else B if >= B cutoff, else C if >= C cutoff, else D if >= D cutoff, else F.
6. required_record (first rule that fits):
   - withdrawn -> withdrawal_form
   - incomplete -> incomplete_form
   - enrolled AND absences is MORE than the absence limit (strictly more; equal to the limit is fine) -> absence_report
   - otherwise -> none
7. enrolled_count = number of students with status enrolled (letter not W and not I).
   flagged_count = number of students whose required_record is not none.
8. Re-check: absences are whole numbers; letters are only A B C D F W I; no extra keys.

## Traps (Do Not Do These)

- Do not count L (late) or E (excused) as absences. Only A.
- Do not drop or reorder students. Withdrawn and incomplete students stay in the list.
- Do not use the scores of withdrawn or incomplete students.
- Do not use the unrounded score for the letter.
- Do not write absence_report for a student at exactly the limit.
- Do not wrap the JSON in ``` fences and do not add notes.

## Example

Input:
GEOG 210 Human Geography - Section 02 Gradebook Export
Policy: midterm 30%, final exam 40%, lab average 30%.
Letter cutoffs: A 90, B 80, C 70, D 60, below 60 is F.
Absence limit: more than 3 absences requires an absence report.
Codes: P present, L late, E excused, A absent.

ID | Name | Attendance | Midterm | Final | Lab Avg | Status
S10482 | Okafor, Dana | PPAPLPPAPP | 84 | 91 | 88.5 | Enrolled
S10517 | Lindqvist, Maren | PAAPAAPAPP | 72 | 65 | 70 | Enrolled
S10533 | Ibarra, Sol | PPPAAAAAAA | 55 | 0 | 60 | Withdrawn
S10561 | Vance, Pru | PPPPPPLPPP | 90 | 0 | 92 | Incomplete

Work for Dana: marks have 10 letters, 2 are A, so absences 2, pct (10-2)/10*100 = 80.0. Score 25.2 + 36.4 + 26.55 = 88.15 -> 88.2 -> B. 2 is not more than 3 -> none.
Work for Maren: 5 A's -> absences 5, pct 50.0. Score 21.6 + 26 + 21 = 68.6 -> D. 5 > 3 -> absence_report.

Output:
{"course_code":"GEOG 210","students":[{"student_id":"S10482","name":"Okafor, Dana","absences":2,"attendance_pct":80.0,"weighted_score":88.2,"letter_grade":"B","required_record":"none"},{"student_id":"S10517","name":"Lindqvist, Maren","absences":5,"attendance_pct":50.0,"weighted_score":68.6,"letter_grade":"D","required_record":"absence_report"},{"student_id":"S10533","name":"Ibarra, Sol","absences":7,"attendance_pct":30.0,"weighted_score":0,"letter_grade":"W","required_record":"withdrawal_form"},{"student_id":"S10561","name":"Vance, Pru","absences":0,"attendance_pct":100.0,"weighted_score":0,"letter_grade":"I","required_record":"incomplete_form"}],"enrolled_count":2,"flagged_count":3}
