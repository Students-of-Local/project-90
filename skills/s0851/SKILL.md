---
name: s0851
description: Review a medical records access log and report whether confidentiality was maintained.
---

# Medical Records Confidentiality Review

## Output

Return one JSON object with exactly these keys and nothing else (no fences, no prose):
{"facility": ..., "records_reviewed": ..., "unauthorized_access_events": ..., "encryption_status": ..., "confidentiality_maintained": ..., "remediation_required": ...}

The reply is passed to scripts/render.py, which computes the final answer. Copy the values below exactly.

## Steps

1. facility: copy the facility name exactly as written, keeping its original capitalization (for example `Harbor Supply Co`). Never lowercase or shorten it.
2. records_reviewed: the total number of access entries (the integer). Count every entry line, not the flagged ones.
3. unauthorized_access_events: the number of entries flagged UNAUTHORIZED. Count only lines whose status is UNAUTHORIZED.
4. encryption_status: read the encryption line. A full or AES-256 at rest statement means `encrypted`. A partial statement means `partially_encrypted`. A none or unencrypted statement means `unencrypted`.
5. Do not compute confidentiality_maintained or remediation_required; render.py derives them. Output only the six fields above.

When a thousands separator appears in a number, remove the comma and keep every digit (`233,000` becomes `233000`).

## Example

Input: Facility: Harbor View Clinic. Total access entries: 14. Flagged UNAUTHORIZED: 0. Encryption: full.
Output: {"facility": "Harbor View Clinic", "records_reviewed": 14, "unauthorized_access_events": 0, "encryption_status": "encrypted"}
