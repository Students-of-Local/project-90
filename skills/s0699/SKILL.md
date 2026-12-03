---
name: s0699
description: Check a preschool special education student record extract for accuracy and completeness against law and district policy, and report IEP, consent, service log, and required-field status.
---

# Preschool Special Education Record Check (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"student_id": "<string>", "iep_status": "<current|overdue|missing>", "consent_status": "<on_file|missing|expired>", "service_log_status": "<complete|incomplete>", "record_complete": <true|false>}

No markdown fences. No prose.

## Steps

1. Copy the student ID exactly as written, keeping its original capitalization.
2. IEP status: if the record says no IEP is on file, use `missing`. If days since the last IEP review are greater than the review interval, use `overdue`. Otherwise use `current`. Note: `current` holds only when days since review are less than or equal to the review interval.
3. Consent status: use the value stated (`on_file`, `missing`, or `expired`).
4. Service log status: `complete` only when sessions logged equal sessions required. If logged is less than required, use `incomplete`.
5. Record complete: `true` only when fields present equal fields required. Otherwise `false`.
6. When removing thousands separators from any number, keep every digit (`233,000` becomes `233000`).

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not copy the student name into the output; output only the ID.
- `current` for IEP status does not mean the review happened today; it only means the interval has not elapsed.
- Do not change the capitalization of the student ID.

## Examples

### Example 1
Input: Student PS-40217. IEP review 120 days ago, interval 365 days. Consent signed. 36 of 36 sessions logged. 14 of 15 required fields present.
Output: {"student_id": "PS-40217", "iep_status": "current", "consent_status": "on_file", "service_log_status": "complete", "record_complete": false}

### Example 2
Input: Student Harbor-7733. No IEP on file. Consent expired. 20 of 25 sessions logged. 15 of 15 required fields present.
Output: {"student_id": "Harbor-7733", "iep_status": "missing", "consent_status": "expired", "service_log_status": "incomplete", "record_complete": true}
