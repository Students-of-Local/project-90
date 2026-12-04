---
name: s0158
description: Maintain logistics records per corporate retention policy; output a JSON summary of record status counts and retention breaches.
---

# Maintain Logistics Records (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"policy_name": "<policy name>", "total_records": <int>, "complete_count": <int>, "incomplete_count": <int>, "missing_fields_count": <int>, "retention_breaches": <int>}

No markdown fences. No prose before or after.

## Steps

1. Copy the policy name exactly as written in the policy line, with original capitalization. Do not add or remove words.
2. Read the retention period in days stated by the policy.
3. Count the records in the input. That count is total_records.
4. For each record, read its status:
   - status `complete` (wording: "complete", "all fields") -> counts toward complete_count.
   - status `incomplete` (wording: "incomplete", "pending") -> counts toward incomplete_count.
   - status `missing_fields` (wording: "missing", "blank") -> counts toward missing_fields_count.
5. For each record, read its age in days. A record is a retention breach only when its age is strictly greater than the retention period. A record whose age equals the retention period is NOT a breach, even though "reached the limit" sounds like one.
6. Write the numbers as plain integers. Remove thousands separators, keeping every digit: `1,100` becomes `1100`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of the policy name (keep "Harbor Retention Standard" as written).
- A record with age exactly equal to the retention period is not a breach.
- Do not count records twice; each record line counts once.

## Examples

### Example 1
Input:
Policy: Harbor Retention Standard. Retention period: 730 days.
Records:
- LR-1021 | 2024-02-11 | Harbor Supply Co | 412.5 kg | complete | age 480 days
- LR-1022 | 2021-06-03 | Quill Freight | 96 kg | missing_fields | age 1100 days
Output:
{"policy_name": "Harbor Retention Standard", "total_records": 2, "complete_count": 1, "incomplete_count": 0, "missing_fields_count": 1, "retention_breaches": 1}

### Example 2
Input:
Policy: Harbor Retention Standard. Retention period: 730 days.
Records:
- LR-2001 | 2023-01-09 | Atlas Haul Ltd | 1,250 kg | incomplete | age 730 days
Output:
{"policy_name": "Harbor Retention Standard", "total_records": 1, "complete_count": 0, "incomplete_count": 1, "missing_fields_count": 0, "retention_breaches": 0}
