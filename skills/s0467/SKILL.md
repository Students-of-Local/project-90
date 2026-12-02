---
name: s0467
description: Review a completed construction drawing package and cost estimate for conformity to standards and arithmetic accuracy.
---

# Drawing and Estimate Review (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, no prose, no fences:
{"project": "<project name>", "standard": "<standard>", "drawing_sheets_reviewed": <int>, "nonconforming_sheets": <int>, "estimate_total": <number>, "recomputed_total": <number>, "arithmetic_accurate": <true|false>, "verdict": "accurate" or "inaccurate"}

## Steps

1. Copy the project name exactly.
2. Set standard to the governing standard named in the input (NEC-2020, NEC-2017, IEC-60364, or local-code).
3. drawing_sheets_reviewed = total sheets in the set.
4. nonconforming_sheets = sheets that fail the standard.
5. estimate_total = the total stated on the estimate.
6. recomputed_total = sum over estimate lines of quantity * unit_cost.
7. arithmetic_accurate = true only if estimate_total equals recomputed_total.
8. verdict = "accurate" if arithmetic_accurate is true and nonconforming_sheets is 0; otherwise "inaccurate".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys.
- Do not round recomputed_total unless the input asks for it.
- Do not mark arithmetic_accurate true when the totals differ.

## Examples

### Example 1
Input: Project "Harbor Lane", NEC-2020, 14 sheets, 2 nonconforming. Lines: Conduit 120 x 4.5, Panel 2 x 850.0. Stated total 2240.0.
Output:
{"project": "Harbor Lane", "standard": "NEC-2020", "drawing_sheets_reviewed": 14, "nonconforming_sheets": 2, "estimate_total": 2240.0, "recomputed_total": 2240.0, "arithmetic_accurate": true, "verdict": "inaccurate"}
