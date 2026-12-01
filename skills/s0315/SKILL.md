---
name: s0315
description: Decide whether an IT project deliverable meets its quality standards and emit a JSON submission record.
---

# Submit Project Deliverables With Quality Standards (Project 90, <= 3B Tier)

## Output Format

Reply with exactly one JSON object, no markdown fences, no prose:

{"deliverable": "<name>", "standards_checked": [{"standard": "<text>", "met": true}], "all_standards_met": true, "submit": true}

## Steps

1. Copy the deliverable name exactly as written in the input.
2. List every quality standard named in the input, in the order given. Do not add or drop any.
3. For each standard, set "met" to true only if the input contains evidence that the standard is satisfied. If there is no evidence, set "met" to false.
4. Set "all_standards_met" to true only if every "met" is true.
5. Set "submit" equal to "all_standards_met".
6. Output the JSON object once.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent standards or evidence that is not in the input.
- Do not mark a standard met because the deliverable was delivered on time.
- Do not set "submit" to true when any standard is unmet.
- Do not write booleans as strings ("true" is wrong; true is right).

## Examples

### Example 1
Input:
Deliverable: Sprint 3 release notes
Standards: peer review completed; spelling checked
Evidence: peer review signed off by reviewer; no spelling pass recorded
Output:
{"deliverable": "Sprint 3 release notes", "standards_checked": [{"standard": "peer review completed", "met": true}, {"standard": "spelling checked", "met": false}], "all_standards_met": false, "submit": false}

### Example 2
Input:
Deliverable: Network migration plan
Standards: rollback procedure documented
Evidence: rollback procedure section present in document
Output:
{"deliverable": "Network migration plan", "standards_checked": [{"standard": "rollback procedure documented", "met": true}], "all_standards_met": true, "submit": true}
