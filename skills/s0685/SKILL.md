---
name: s0685
description: Check a student record packet for required-field completeness and accuracy and report corrections.
---

# Student Record Compliance Check (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences.

{"student_id": "<copied student id>", "record_status": "<one enum value>", "missing_fields": [<enum values>], "inaccurate_fields": [<enum values>], "corrections": <integer>}

## Steps

1. Copy the student identifier exactly, with its original capitalization (for example `STU-1203`).
2. Count the required fields present in the packet (enrollment date, guardian contact, attendance total, grade entries, policy signoff). This is `required_fields_present`.
3. Compare the recorded attendance total with the sum of the daily entries. If they differ, the attendance total is inaccurate.
4. Check each grade entry for a valid value and date. Count the valid ones.
5. Fill `missing_fields` with the required fields that are absent. Use `none` alone if nothing is missing.
6. Fill `inaccurate_fields` with fields that are present but wrong. Use `none` alone if nothing is wrong.
7. Set `record_status`: `complete_and_accurate` if nothing is missing or wrong; `incomplete` if only missing; `inaccurate` if only wrong; `incomplete_and_inaccurate` if both.
8. Set `corrections` to the number of entries in `missing_fields` plus `inaccurate_fields`, not counting `none`.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Copy the student id with its original capitalization.
- Do not drop digits from totals. Remove thousands separators but keep every digit.
- `active` means the cue phrase `currently enrolled` or `active`, not merely a recent date.
- `none` must appear alone, never mixed with other values.

## Examples

### Example 1
Input: Student STU-1203, currently enrolled. Packet has all 5 required fields. Recorded attendance 172, daily entries sum to 172. 14 valid grade entries.
Output:
{"student_id": "STU-1203", "record_status": "complete_and_accurate", "missing_fields": ["none"], "inaccurate_fields": ["none"], "corrections": 0}

### Example 2
Input: Student Harbor Supply Co record STU-88, transferred out. Guardian contact absent. Recorded attendance 150, daily entries sum to 158.
Output:
{"student_id": "STU-88", "record_status": "incomplete_and_inaccurate", "missing_fields": ["guardian_contact"], "inaccurate_fields": ["attendance_total"], "corrections": 2}
