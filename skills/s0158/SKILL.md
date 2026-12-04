---
name: s0158
description: Maintain logistics shipment records against a corporate policy and report per-shipment compliance.
---

# Maintain Logistics Records (s0158)

## Output Format

Return one JSON object, no markdown fences, no prose:

{"policy_id": "<policy id>", "records": [{"shipment_id": "<id>", "status": "<maintained|incomplete|noncompliant>", "missing_fields": <integer>}], "compliant_count": <integer>}

## Steps

1. Copy the policy identifier exactly, with its original capitalization (Policy LG-204).
2. Find the required field count stated by the policy.
3. For each shipment row, copy the shipment identifier exactly as written.
4. missing_fields = required field count minus fields present for that shipment. Never negative.
5. status: "maintained" when missing_fields is 0; "incomplete" when 1 or 2 are missing; "noncompliant" when 3 or more are missing.
6. compliant_count is the number of records whose status is "maintained".
7. Keep records in the same order as the input rows.

## Traps

- Copy strings character for character, including capital letters.
- Count every row; do not drop a shipment.
- An "incomplete" record is not "maintained" even if it is close.
- Numbers are plain integers, never strings.

## Examples

Input facts: policy Policy LG-204 requires 4 fields; SH-1107 has 4 present; SH-1108 has 2 present.
Output:
{"policy_id": "Policy LG-204", "records": [{"shipment_id": "SH-1107", "status": "maintained", "missing_fields": 0}, {"shipment_id": "SH-1108", "status": "incomplete", "missing_fields": 2}], "compliant_count": 1}
