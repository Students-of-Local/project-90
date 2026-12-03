---
name: s0851
description: Review a medical records access log and report whether confidentiality was maintained.
---

# Medical Records Confidentiality Review (Project 90)

## Output Format

Return one JSON object with exactly these keys, no fences, no extra prose:
{"facility": ..., "records_reviewed": ..., "unauthorized_access_events": ..., "encryption_status": ..., "confidentiality_maintained": ..., "remediation_required": ...}

## Steps

1. Copy the facility name exactly as written in the log header, with its original capitalization.
2. Count the record access entries as records_reviewed.
3. Count entries flagged UNAUTHORIZED as unauthorized_access_events.
4. Set encryption_status from the encryption line: "full" -> encrypted, "partial" -> partially_encrypted, "none" -> unencrypted.
5. confidentiality_maintained is "yes" only when unauthorized_access_events is 0 AND encryption_status is encrypted; otherwise "no".
6. remediation_required: none if confidentiality is maintained; access_review if only unauthorized events exist; encryption_upgrade if only encryption is deficient; both if both.

## Traps

- Do not wrap output in fences.
- Copy names exactly. Do not drop or change words.
- "yes" requires zero unauthorized events AND full encryption.

## Example

Input: Facility: Harbor View Clinic. Entries: 14 access records, 0 flagged UNAUTHORIZED. Encryption: full.
Output: {"facility": "Harbor View Clinic", "records_reviewed": 14, "unauthorized_access_events": 0, "encryption_status": "encrypted", "confidentiality_maintained": "yes", "remediation_required": "none"}
