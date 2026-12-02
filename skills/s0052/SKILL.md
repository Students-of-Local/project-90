---
name: s0052
description: Compute budget totals, remaining balance, over-budget flag and per-line variance from a clinical study budget and its disbursements.
---

# Clinical Study Budget and Disbursement Reconciliation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no extra prose:

{"study_name": "<copied study name>", "total_planned": <number>, "total_disbursed": <number>, "remaining_balance": <number>, "over_budget": <true|false>, "lines": [{"category": "<copied category>", "variance": <number>, "status": "under|on_plan|over"}]}

## Steps

1. Copy the study name exactly, keeping original capitalization.
2. total_planned = sum of every line's planned amount.
3. total_disbursed = sum of every line's disbursed amount.
4. remaining_balance = appropriation - total_disbursed.
5. over_budget = true only if total_disbursed is strictly greater than the appropriation.
6. For each line, variance = disbursed - planned.
7. For each line status: "over" if variance > 0, "under" if variance < 0, "on_plan" if variance is exactly 0.
8. Keep every line, in input order. Copy category names exactly.
9. Remove thousands separators while keeping every digit: 233,000 becomes 233000.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not round numbers; write them exactly.
- Do not treat "on_plan" as meaning within a range: it holds only when variance is exactly 0.
- Do not drop lines.

## Examples

### Example 1
Input: Study: Harbor Respiratory Trial. Appropriation 250000. Site fees planned 120000 disbursed 118500. Subject stipends planned 60000 disbursed 64200.
Output: {"study_name": "Harbor Respiratory Trial", "total_planned": 180000, "total_disbursed": 182700, "remaining_balance": 67300, "over_budget": false, "lines": [{"category": "Site fees", "variance": -1500, "status": "under"}, {"category": "Subject stipends", "variance": 4200, "status": "over"}]}
