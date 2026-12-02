---
name: s0170
description: Summarize operational results and financial performance against specified objectives into a fixed structured report.
---

# Operational Results Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with keys in this order:

{"period": "<period>", "objectives": [{"name": "<name>", "target": <number>, "actual": <number>, "status": "met" or "not_met"}], "budget_planned": <number>, "budget_actual": <number>, "variance_percent": <number>}

No markdown fences. No prose.

## Steps

1. Copy the period label exactly as written.
2. For each objective, copy name, target, and actual exactly.
3. Set status to "met" if actual >= target, else "not_met".
4. Copy budget_planned and budget_actual.
5. Compute variance_percent = (budget_actual - budget_planned) / budget_planned * 100, rounded to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent objectives not in the input.
- Do not swap target and actual.

## Examples

### Example 1
Input: Period Q2 2026. Site recovery drills target 4 actual 4. Planned 1000 actual 1100.
Output: {"period": "Q2 2026", "objectives": [{"name": "Site recovery drills", "target": 4, "actual": 4, "status": "met"}], "budget_planned": 1000, "budget_actual": 1100, "variance_percent": 10.0}
