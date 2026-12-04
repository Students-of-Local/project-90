---
name: s1386
description: Compare a CNC program printout against blueprint specification values and report per-feature match status.
---

# CNC Program vs Blueprint Comparison (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no markdown fences, no prose:

{"part_number": "<part number>", "overall": "pass" or "fail", "results": [{"feature_name": "<name>", "status": "match" or "mismatch" or "missing"}]}

## Steps

1. Copy the part number exactly as printed, character for character, with its original capitalization.
2. For each feature listed on the blueprint, in the order given, find the commanded value in the program printout.
3. Compare the program value to the blueprint value. Equal values give `match`. A different value gives `mismatch`. No command for the feature gives `missing`.
4. Copy each feature name exactly as written, with its original capitalization.
5. If any feature is `mismatch` or `missing`, `overall` is `fail`. Otherwise `overall` is `pass`.
6. Keep every feature from the blueprint, one result per feature. Do not drop or merge features.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the case of the part number or feature names.
- Do not drop a feature because it matched.
- A value that differs by any amount is a `mismatch`, even if it looks close.

## Examples

### Example 1
Input: Part PN-4471. Blueprint Bore A diameter 12.5 mm, Slot width 8.0 mm. Program commands Bore A 12.5 mm and Slot width 8.2 mm.
Output:
{"part_number": "PN-4471", "overall": "fail", "results": [{"feature_name": "Bore A diameter", "status": "match"}, {"feature_name": "Slot width", "status": "mismatch"}]}

### Example 2
Input: Part Harbor Rail Clip. Blueprint Hole pitch 25.0 mm, Edge chamfer 1.5 mm. Program commands Hole pitch 25.0 mm and no chamfer command.
Output:
{"part_number": "Harbor Rail Clip", "overall": "fail", "results": [{"feature_name": "Hole pitch", "status": "match"}, {"feature_name": "Edge chamfer", "status": "missing"}]}
