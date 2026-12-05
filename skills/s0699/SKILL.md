---
name: s0699
description: Maintain a preschool special education student record packet: check required elements, flag inconsistent entries, give corrections and follow-up actions.
---

# Maintain Student Records (Project 90, <= 3B Tier)

You are given one student-record packet. Maintain the record: check each required element, flag inconsistencies, list corrections to enter, and list follow-up actions. Never invent a value that is not in the packet.

## Output Format

Return one JSON object with exactly these keys, and no markdown fences or prose:

{"student_id": "...", "record_status": "...", "element_checks": [...], "entry_corrections": [...], "follow_up_actions": [...]}

- `student_id`: copy the student identifier exactly as written in the packet.
- `record_status`: one of `complete`, `incomplete`, `inconsistent`.
- `element_checks`: one item per element, each `{"element": ..., "status": ...}`. Elements are, in this order: `enrollment_date`, `consent_date`, `iep_date`, `service_minutes`, `attendance_days`, `guardian_notice_date`. Status is `present`, `missing`, or `inconsistent`.
- `entry_corrections`: one item per entry the packet marks wrong, `{"entry": ..., "correct_value": ...}`, copied exactly from the packet.
- `follow_up_actions`: items `{"action": ...}` from `obtain_consent`, `send_guardian_notice`, `complete_iep_review`, `correct_entry`, `record_service_minutes`. Use `none` alone when nothing needs doing.

## Steps

1. Copy `student_id` exactly.
2. Enrollment: `present` only if enrollment is recorded and a date is given. Otherwise `missing`.
3. Consent: `present` only if consent is `signed` with a date. Otherwise `missing`; add `obtain_consent`.
4. IEP: `present` if status is `current` with a date. If status is `overdue`, mark `inconsistent` and add `complete_iep_review`. Otherwise `missing` and add `complete_iep_review`.
5. Service minutes: `present` if logged minutes are at least required minutes. Otherwise `inconsistent`; add `record_service_minutes`.
6. Attendance: `present` if days recorded is between 0 and days in session (days in session greater than 0). Otherwise `inconsistent`.
7. Guardian notice: `present` only if notice was sent with a date. Otherwise `missing`; add `send_guardian_notice`.
8. Copy every entry in the packet's corrections list into `entry_corrections`, keeping the packet's wording.
9. If any correction exists, add `correct_entry`.
10. `record_status`: `incomplete` if any element is `missing`; else `inconsistent` if any is `inconsistent`; else `complete`.
11. If no follow-up action applies, output `[{"action": "none"}]`.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not treat an overdue IEP as current.
- Do not estimate or fill missing dates. An empty date means `missing`.
- Do not compare minutes or days as text; compare them as numbers.
- Do not drop a correction because it looks minor.

## Example

Input packet: student `PS-4471`, enrollment yes on 2025-09-02, consent missing, IEP current 2025-08-14, logged 540 of 600 required minutes, attendance 38 of 40 days, notice not sent, correction: Attendance days -> 38.

Output:
{"student_id": "PS-4471", "record_status": "incomplete", "element_checks": [{"element": "enrollment_date", "status": "present"}, {"element": "consent_date", "status": "missing"}, {"element": "iep_date", "status": "present"}, {"element": "service_minutes", "status": "inconsistent"}, {"element": "attendance_days", "status": "present"}, {"element": "guardian_notice_date", "status": "missing"}], "entry_corrections": [{"entry": "Attendance days", "correct_value": "38"}], "follow_up_actions": [{"action": "obtain_consent"}, {"action": "record_service_minutes"}, {"action": "send_guardian_notice"}, {"action": "correct_entry"}]}
