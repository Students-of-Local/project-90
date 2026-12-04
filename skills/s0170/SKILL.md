---
name: s0170
description: Prepare a summary report of operational results and financial performance against each specified objective.
---

# Continuity Results Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `program`, `period`, `results`. `results` is a list with one object per objective, in input order. Each object has `objective`, `kind`, `target`, `actual`, `variance`, `status`. No markdown fences, no prose.

## Steps

1. Copy `program` and `period` exactly as they appear in the input header, keeping original capitalization.
2. For each objective line, copy the objective name exactly, keeping original capitalization.
3. Set `kind` to `financial` if the line is about cost, spend, budget, revenue or savings; otherwise `operational`.
4. Read `target` and `actual` as numbers. Remove commas: `233,000` becomes `233000`. Keep every digit.
5. Compute `variance` = `actual` minus `target`. Keep the sign.
6. Set `status` from the status word in the records: `met` for "met target" or "on target"; `exceeded` for "exceeded" or "above target"; `missed` for "missed" or "below target".
7. Check the JSON before answering: every key present, no extra keys, numbers are numbers not strings.

## Traps (Do Not Do These)

- Do not change capitalization of names. `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not drop digits when removing commas.
- Do not output numbers as strings.
- Do not add an objective that is not in the input.

## Examples

### Example 1
Input:
Program: Harbor Supply Co Continuity. Period: FY2025 Q3.
- Recovery drill completion: target 12, actual 14, status exceeded.
- Recovery cost ceiling: target 233,000, actual 241,500, status missed.
Output:
{"program": "Harbor Supply Co Continuity", "period": "FY2025 Q3", "results": [{"objective": "Recovery drill completion", "kind": "operational", "target": 12, "actual": 14, "variance": 2, "status": "exceeded"}, {"objective": "Recovery cost ceiling", "kind": "financial", "target": 233000, "actual": 241500, "variance": 8500, "status": "missed"}]}
