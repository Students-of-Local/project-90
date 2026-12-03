---
name: s1325
description: Verify each equipment database record against the stated install-status rule and report pass or fail with counts.
---

# Database Verification (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with keys `records`, `pass_count`, `fail_count`. No prose, no fences.

## Steps

1. Read every record in the input. Keep the record ID exactly as written, including capitalization (`EQ-1001`).
2. For each record, the status is `pass` when the install status is `installed` and the port count is greater than zero. Otherwise it is `fail`.
3. Count the passing records into `pass_count` and the failing records into `fail_count`.
4. Keep records in the input order.

## Traps (Do Not Do These)

- Do not change the case of any record ID.
- `pending` and `removed` are both `fail`.
- A port count of zero is `fail` even when status is `installed`.

## Examples

### Example 1
Input:
Record EQ-1001, serial SN-88213, installed, 24 ports.
Record EQ-1002, serial SN-88214, pending, 8 ports.

Output:
{"records": [{"record_id": "EQ-1001", "status": "pass"}, {"record_id": "EQ-1002", "status": "fail"}], "pass_count": 1, "fail_count": 1}
