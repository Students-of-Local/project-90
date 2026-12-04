---
name: s0699
description: Review preschool special-education student record packets and report, per student, record completeness, date inconsistencies, and the compliant next action.
---

# Maintain Accurate and Complete Student Records (Project 90, <= 3B Tier)

## Task

The input is a student-record packet: one block per student. Each block lists the student ID, date of birth, guardian name, enrollment date, service plan date, consent date, and attendance rows. Some fields may be blank, absent, or stated in prose.

For each student, decide:
1. Which required fields are missing.
2. Whether dates conflict (service before enrollment, or service before consent).
3. The record status and the action.

## Output Format

Output ONLY one JSON object, no markdown fences, no prose:

{"students": [{"student_id": "...", "record_status": "...", "missing_fields": [...], "inconsistent_fields": [...], "action": "..."}]}

One object per student, in input order.

## Steps

1. Find every student block. Copy `student_id` exactly as written (keep the prefix and digits, do not change case).
2. For each student, check these five required fields. A field is missing if it is absent, blank, or written as "not on file" / "n/a":
   - date_of_birth -> `date_of_birth`
   - guardian name -> `guardian_name`
   - enrollment date -> `enrollment_date`
   - service plan date -> `service_plan_date`
   - consent date -> `consent_date`
   If the attendance section lists zero rows, add `attendance_entry` to `missing_fields`.
3. Date conflicts, checked only when both dates are present:
   - If the service plan date is earlier than the enrollment date, add `enrollment_vs_service_date` to `inconsistent_fields`.
   - If the service plan date is earlier than the consent date, add `consent_vs_service_date` to `inconsistent_fields`.
   - If neither applies, `inconsistent_fields` is `["none"]`.
   Note: a date equal to another date is NOT a conflict.
4. record_status:
   - Any conflict -> `inconsistent`.
   - Else any missing field -> `incomplete`.
   - Else -> `complete`.
5. action:
   - `inconsistent` -> `correct_and_refile`.
   - `incomplete` -> `request_missing_items`.
   - `complete` -> `file_as_is`.
   Use `escalate_to_records_office` only if the packet itself says the record is unrecoverable.
6. Keep the lists in the order the rules above produce them. Do not add values that are not listed here.

## Traps

- Do not wrap the output in ``` fences.
- Do not change student IDs, names, or dates. Copy them as written.
- A blank date of birth is missing; do not guess a date.
- Equal dates are not a conflict.
- A conflict makes the status `inconsistent` even if fields are also missing; then action is `correct_and_refile`.
- Do not invent fields that are not in the input.

## Example

Input:
Student PS-1190. Date of birth: blank. Guardian: Tobias Reyl. Enrollment 2025-10-01. Service plan 2025-10-08. Consent 2025-10-06. Attendance rows: 6.

Output:
{"students": [{"student_id": "PS-1190", "record_status": "incomplete", "missing_fields": ["date_of_birth"], "inconsistent_fields": ["none"], "action": "request_missing_items"}]}
