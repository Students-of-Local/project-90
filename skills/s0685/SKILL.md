---
name: s0685
description: Audit a student-records register (required documents and attendance counts) and output, per student, the attendance check, the number of problem documents, and the file action needed, as one JSON object.
---

# Student Records Audit (Project 90, <= 3B Tier)

A school register lists student files. For each student you check two things:
(1) are the attendance numbers accurate, (2) are the required documents complete.
Then you name the action. Output ONE JSON object. No ``` fences, no extra words.

## Output Format

{"school":"<school name>","records":[{"student":"<name>","attendance_check":"matches","problem_count":0,"action":"no_action"}],"flagged_count":0}

- `school`: the school name copied character for character from the heading (example: `Willow Creek Elementary`).
- `records`: ONE entry for EVERY student, in the same order as the register. Never skip or reorder.
- `student`: the name copied character for character (keep capitals, hyphens, middle names).
- Keys in each entry, in this order: student, attendance_check, problem_count, action.
- Numbers are plain digits, not strings.

## Steps (do them for each student, one at a time)

1. Find the student's row or block. The register may be a table with a header row, one line per student, or a small block per student. Columns may be in any order: read the header or the labels. Ignore other columns (grade, ID, tardies, teacher, notes).
2. Attendance. Find days enrolled (also "days in membership", "enrolled"), days present (also "attended"), days absent (also "absences"). Add present + absent.
   - sum equals enrolled -> `attendance_check` = "matches"
   - sum is anything else (bigger OR smaller) -> `attendance_check` = "mismatch"
3. Documents. There are exactly three: birth certificate, immunization record, emergency contact form. Look at the status of each:
   - on file / received / verified -> OK, does not count
   - missing / not received / blank -> problem, counts 1
   - expired / lapsed / out of date -> problem, counts 1
   `problem_count` = how many of the three are problems (0, 1, 2 or 3). Note: "expired" is a problem even though a paper exists.
4. Action, from this table (use `attendance_check` and `problem_count`):

   | attendance_check | problem_count | action |
   |---|---|---|
   | matches | 0 | no_action |
   | matches | 1, 2 or 3 | request_documents |
   | mismatch | 0 | correct_attendance |
   | mismatch | 1, 2 or 3 | correct_and_request |

5. `flagged_count` = how many students have an action that is NOT `no_action`. Count after finishing all students.
6. Check before answering: same number of entries as students; names copied exactly; flagged_count matches.

## Traps (Do Not Do These)

- Do not decide a mismatch by guessing: really add present + absent and compare with enrolled.
- A student can have attendance "matches" and still need documents, and the other way round.
- Do not count the attendance mismatch inside `problem_count`; it counts documents only.
- Do not drop students who need no action; they get `no_action`.
- Do not change names (no initials, no reordering, no added IDs).
- Do not add keys or notes. Do not wrap in ``` fences.

## Example 1 (table)

Input:
Willow Creek Elementary - Student Records Audit
Policy: birth certificate, immunization record and emergency contact must be on file; present + absent must equal days enrolled.
| Student | Birth cert | Immunization | Emergency contact | Enrolled | Present | Absent |
| Ana Petrova | received | verified | on file | 120 | 114 | 6 |
| Ben Okafor | on file | expired | received | 120 | 110 | 12 |

Work: Ana: 114+6=120 equals 120 -> matches; all three OK -> 0; no_action.
Ben: 110+12=122, not 120 -> mismatch; immunization expired -> 1; correct_and_request.
flagged_count = 1.

Output:
{"school":"Willow Creek Elementary","records":[{"student":"Ana Petrova","attendance_check":"matches","problem_count":0,"action":"no_action"},{"student":"Ben Okafor","attendance_check":"mismatch","problem_count":1,"action":"correct_and_request"}],"flagged_count":1}

## Example 2 (one line per student)

Input:
Cedar Hill Elementary records check, spring term
Li Wei Chen: birth certificate missing; immunization lapsed; emergency contact blank; enrolled 90, present 88, absent 2.
Maya Okonkwo-Reyes: birth certificate on file; immunization verified; emergency contact on file; enrolled 90, present 80, absent 6.
Tom Hadley: birth certificate received; immunization on file; emergency contact not received; enrolled 90, present 85, absent 5.

Work: Li Wei Chen: 88+2=90 -> matches; three problems -> 3; request_documents.
Maya: 80+6=86, not 90 -> mismatch; no document problems -> 0; correct_attendance.
Tom: 85+5=90 -> matches; emergency contact not received -> 1; request_documents.
flagged_count = 3.

Output:
{"school":"Cedar Hill Elementary","records":[{"student":"Li Wei Chen","attendance_check":"matches","problem_count":3,"action":"request_documents"},{"student":"Maya Okonkwo-Reyes","attendance_check":"mismatch","problem_count":0,"action":"correct_attendance"},{"student":"Tom Hadley","attendance_check":"matches","problem_count":1,"action":"request_documents"}],"flagged_count":3}
