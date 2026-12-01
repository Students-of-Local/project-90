---
name: s0315
description: Produce a JSON submission record for an IT project deliverable, stating submission, timeliness and quality-standard adherence.
---

# Submit Project Deliverables With Quality Standards (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, in this order:

{"deliverable": "<name>", "submitted": true|false, "on_time": true|false, "quality_criteria_passed": <int>, "quality_criteria_total": <int>, "meets_quality_standards": true|false}

No markdown fences, no prose.

## Steps

1. Copy the deliverable name exactly as written.
2. submitted = true if a submission date is given; false if it is "none" or missing.
3. on_time = true only if submitted is true AND submission date is on or before the due date.
4. Copy quality_criteria_passed and quality_criteria_total as integers.
5. meets_quality_standards = true only if every criterion passed (passed equals total and total is greater than 0).
6. Check that every key is present and every value has the right JSON type.

## Traps (Do Not Do These)

- Do not treat a late submission as on time.
- Do not mark meets_quality_standards true when any criterion failed.
- Do not write booleans as strings.
- Do not add keys.

## Examples

### Example 1
Input: Deliverable "Sprint 4 Test Report" due 2024-03-10, submitted 2024-03-09, criteria passed 4 of 4.
Output:
{"deliverable": "Sprint 4 Test Report", "submitted": true, "on_time": true, "quality_criteria_passed": 4, "quality_criteria_total": 4, "meets_quality_standards": true}

### Example 2
Input: Deliverable "Migration Plan v2" due 2024-05-01, not submitted, criteria passed 2 of 5.
Output:
{"deliverable": "Migration Plan v2", "submitted": false, "on_time": false, "quality_criteria_passed": 2, "quality_criteria_total": 5, "meets_quality_standards": false}
