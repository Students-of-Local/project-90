---
name: s0315
description: Submit IT project deliverables ensuring adherence to quality standards and gate criteria.
---

# IT Project Deliverable Submission Review (Project 90, <= 3B Tier)

Evaluate deliverable quality metrics against acceptance thresholds and determine formal submission status.

## Output Format

Return ONLY a single valid JSON object without markdown fences, extra prose, or comments:

```json
{
  "project_id": "<project_id>",
  "deliverable_id": "<deliverable_id>",
  "test_pass_rate_pct": 0.0,
  "critical_defects_count": 0,
  "meets_quality_standards": true,
  "submission_decision": "APPROVED"
}
```

## Decision Rules

1. `test_pass_rate_pct`: Copy the test pass rate percentage exactly as given.
2. `critical_defects_count`: Copy the number of critical defects found.
3. `meets_quality_standards`:
   - `true` if `test_pass_rate_pct >= min_pass_rate_pct` AND `critical_defects_count <= max_critical_defects`.
   - `false` otherwise.
4. `submission_decision`:
   - If `meets_quality_standards` is `true`: "APPROVED"
   - If `meets_quality_standards` is `false`:
     - If `critical_defects_count > max_critical_defects`, set to "REJECTED"
     - Else (only test pass rate failed), set to "REVISE_AND_RESUBMIT"

## Traps

- Do not wrap the JSON output in markdown blocks (no ``` or ```json).
- Do not output trailing commas or extraneous whitespace.
- Keep boolean values lowercase (`true` or `false`).

## Example

Input:
Project: PRJ-901
Deliverable: DEL-101
Min Pass Rate: 95.0%
Actual Pass Rate: 98.5%
Max Critical Defects: 0
Actual Critical Defects: 0

Output:
{"project_id":"PRJ-901","deliverable_id":"DEL-101","test_pass_rate_pct":98.5,"critical_defects_count":0,"meets_quality_standards":true,"submission_decision":"APPROVED"}
