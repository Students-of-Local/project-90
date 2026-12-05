---
name: s1386
description: Compare a CNC program printout against a part spec and report each feature as within, out, or missing.
---

# CNC Program vs Spec Comparison (Project 90, <= 3B Tier)

## Output Format

One JSON object, no fences, no prose:
{"part_no": "<part number>", "results": [{"name": "<feature name>", "status": "within"}]}

One result per spec feature, in spec order.

## Steps

1. Copy the part number exactly as written on the spec sheet, without the Rev suffix.
2. For each spec feature, take its nominal and tolerance from the spec sheet.
3. Find the program move labelled with that feature name. Read its commanded value.
4. If no move carries that feature name, status is missing.
5. Otherwise, if the commanded value is within nominal plus or minus tolerance (inclusive), status is within. If outside, status is out.
6. Copy feature names exactly, with original capitalization.

## Traps

- Do not wrap output in fences.
- A value exactly on the tolerance limit is within.
- Do not use review notes that restate a status; compute from the numbers.

## Examples

Spec: Bore A nominal 25.0 tol 0.05. Program: Bore A commanded 25.03.
Result: {"name": "Bore A", "status": "within"}

Spec: Slot width nominal 8.0 tol 0.02. Program: Slot width commanded 8.07.
Result: {"name": "Slot width", "status": "out"}
