---
name: s1134
description: Report, for each feedback item in a desktop publishing monitor log, whether a modification is needed and its status.
---

# Monitor Feedback Review (s1134)

## Output Format

Return one JSON object, no code fences, no prose:

{"project": "<project name copied exactly>", "items": [{"item_id": "<id>", "revision_needed": "yes" or "no", "status": "open" or "done"}]}

## Steps

1. Copy the project name exactly, keeping original capitalization.
2. For each feedback entry, in input order, copy its item_id exactly.
3. revision_needed is "yes" when the entry asks for a modification, revision, change or correction. It is "no" when the entry says approved, no change, or as is.
4. status is "done" when the entry says applied, completed or done; otherwise "open".
5. Output one item per feedback entry, in input order. Do not skip any.

## Traps

- Do not wrap output in fences.
- Do not drop items that need no revision; include them with "no".
- Copy names and ids exactly.

## Examples

Input: Project: Harbor Supply Co catalog. FB-1: Modify the cover logo spacing, pending. FB-2: Page 4 approved as is, applied.
Output: {"project": "Harbor Supply Co catalog", "items": [{"item_id": "FB-1", "revision_needed": "yes", "status": "open"}, {"item_id": "FB-2", "revision_needed": "no", "status": "done"}]}
