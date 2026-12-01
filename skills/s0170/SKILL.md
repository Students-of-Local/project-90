---
name: s0170
description: Produce a JSON operational/financial summary report comparing stated results against stated objectives.
---

# Business Continuity Report Summary (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no markdown fences, no prose:

{"report_title": "...", "period": "...", "objectives": [{"name": "...", "target": 0, "actual": 0, "status": "met|partially_met|not_met"}], "financial_summary": {"budget": 0, "spend": 0, "variance": 0}, "accomplishments": ["..."], "overall_status": "on_track|at_risk|off_track"}

## Steps

1. Copy report_title and period exactly as written in the input.
2. For each objective, in input order, copy name, target, and actual exactly.
3. Set status: actual >= target gives "met"; actual >= 0.9*target gives "partially_met"; otherwise "not_met".
4. financial_summary.budget = stated budget; spend = stated spend; variance = budget - spend.
5. accomplishments: copy each stated accomplishment, in order, unchanged.
6. overall_status: "on_track" if all objectives are met; "off_track" if any is not_met; otherwise "at_risk".
7. Check the JSON is valid and all required keys are present.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent objectives, numbers, or accomplishments not in the input.
- Do not reorder objectives.
- Do not change numbers or units.

## Examples

### Example 1
Input: Report "Ops Review" for 2025-Q1. Objective "Drills" target 4 actual 4. Budget 100 spend 90. Accomplishment: "Trained staff".
Output:
{"report_title": "Ops Review", "period": "2025-Q1", "objectives": [{"name": "Drills", "target": 4, "actual": 4, "status": "met"}], "financial_summary": {"budget": 100, "spend": 90, "variance": 10}, "accomplishments": ["Trained staff"], "overall_status": "on_track"}
