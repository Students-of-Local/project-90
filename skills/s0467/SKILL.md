---
name: s0467
description: Review a completed construction drawing package and cost estimate for conformity to standards and arithmetic accuracy.
---

# Drawing and Estimate Review

## Output Format

Return ONLY one JSON object, no prose, no fences:
{"project": "<project name>", "standard": "<standard>", "drawing_sheets_reviewed": <int>, "nonconforming_sheets": <int>, "estimate_total": <number>, "lines": [{"quantity": <int>, "unit_cost": <number>}, ...]}

The lines array must contain every estimate line item, copying quantity and unit_cost exactly. Do not compute totals; a script does the arithmetic.

## Steps

1. Copy the project name exactly.
2. Set standard to the governing standard named in the input: NEC-2020, NEC-2017, IEC-60364, or local-code. Write "local-code" for any local code or local amendments wording.
3. drawing_sheets_reviewed = total sheets in the set.
4. nonconforming_sheets = number of sheets that fail the standard (0 if none stated).
5. estimate_total = the total stated on the estimate, as a plain number.
6. lines = one entry per estimate line item: its quantity and its unit cost.

## Example

Input: Project "Harbor Lane", NEC-2020, 14 sheets, 2 nonconforming. Lines: Conduit 120 at 4.5, Panel 2 at 850.0. Stated total 2240.0.
Output:
{"project": "Harbor Lane", "standard": "NEC-2020", "drawing_sheets_reviewed": 14, "nonconforming_sheets": 2, "estimate_total": 2240.0, "lines": [{"quantity": 120, "unit_cost": 4.5}, {"quantity": 2, "unit_cost": 850.0}]}
