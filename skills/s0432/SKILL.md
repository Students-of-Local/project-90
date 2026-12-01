---
name: s0432
description: Produce a review/inspection checklist for a completed solar installation project, one line per check with a status.
---

# Solar Installation Completion Checklist (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no markdown fences, no prose:

{"project_name": "<name>", "checklist": [{"area": "<area>", "item": "<item text>", "status": "<status>"}]}

- area is one of: array, wiring, mounting, inverter, grounding, documentation.
- status is one of: pass, fail, not_verified.

## Steps

1. Copy the project name exactly as written in the input.
2. List each inspection item the input mentions, one checklist entry per item.
3. Copy the item text as written in the input.
4. Set area from the item's subject using the cue words in the input.
5. Set status: "passed" or "verified" -> pass; "failed" -> fail; "not verified" or "pending" -> not_verified.
6. Do not add items the input does not mention.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent items, statuses, or project names.
- Do not use status values other than pass, fail, not_verified.

## Examples

### Example 1
Input: Project Harbor Ridge Array 2. Wiring torque check passed. Racking bolt torque not verified.
Output:
{"project_name": "Harbor Ridge Array 2", "checklist": [{"area": "wiring", "item": "Wiring torque check", "status": "pass"}, {"area": "mounting", "item": "Racking bolt torque", "status": "not_verified"}]}
