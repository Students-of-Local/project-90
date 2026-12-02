---
name: s0338
description: Extract project cost and schedule figures; a script computes earned value metrics.
---

# Network Project Cost & Schedule Control

You do NOT calculate anything. Copy five values from the input into JSON. `scripts/render.py` computes CV, SV, CPI, SPI, EAC and the statuses.

## Steps

1. Find the project name (exact text, e.g. after "Project:" or "project" / "review"; no trailing period).
2. Find the four numbers. Abbreviations: PV = planned value, EV = earned value, AC = actual cost, BAC = budget at completion (baseline budget).
3. Write each number as a plain number: no `$`, no commas, no quotes. `66,120` becomes `66120`.
4. Do not mix them up: planned value is PV, earned value is EV, actual cost is AC.
5. Reply with ONLY this JSON object (no other fields, no computed values):

{
  "project_name": "<name>",
  "planned_value": <number>,
  "earned_value": <number>,
  "actual_cost": <number>,
  "budget_at_completion": <number>
}

## Example

Input: Please review Load Balancer Modernization. The baseline budget (BAC) is 87,000 and to date the planned value is 66,120, earned value 61,770 and actual cost 69,800.

Reply:
{
  "project_name": "Load Balancer Modernization",
  "planned_value": 66120,
  "earned_value": 61770,
  "actual_cost": 69800,
  "budget_at_completion": 87000
}

The runner then turns this into the full report. If it prints a line starting with `FIX:`, correct your reply as it says and answer again with only the five fields.
