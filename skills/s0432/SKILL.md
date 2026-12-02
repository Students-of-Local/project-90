---
name: s0432
description: Produce a structured review/inspection checklist for a completed solar installation project as a JSON object.
---

# Solar Installation Review Checklist (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"project": "<project name>", "items": [{"area": "<area>", "check": "<check>", "status": "<status>"}]}

- area must be one of: array, wiring, mounting, inverter, grounding, documentation
- check must be one of: verify_panel_count, verify_torque, verify_grounding, verify_labels, verify_inverter_commissioned, verify_permits
- status must be one of: pass, fail, not_applicable

## Steps

1. Read the project name exactly as written.
2. Include one item for each check listed above, in the order given.
3. Set grounding status from the grounding note: verified/passed -> pass; not verified/failed -> fail; not mentioned -> not_applicable.
4. Use the matching area for each check.
5. Output only the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent areas, checks or statuses outside the lists.
- Do not add keys beyond project and items.

## Examples

### Example 1
Input: Project "Harbor Field Array". Grounding verified.
Output:
{"project": "Harbor Field Array", "items": [{"area": "array", "check": "verify_panel_count", "status": "pass"}, {"area": "mounting", "check": "verify_torque", "status": "not_applicable"}, {"area": "grounding", "check": "verify_grounding", "status": "pass"}, {"area": "documentation", "check": "verify_labels", "status": "not_applicable"}, {"area": "inverter", "check": "verify_inverter_commissioned", "status": "not_applicable"}, {"area": "documentation", "check": "verify_permits", "status": "not_applicable"}]}
