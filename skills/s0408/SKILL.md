---
name: s0408
description: Plan work assignments from worker performance, machine capacity, schedule, and anticipated delays, returning JSON.
---

# Work Assignment Planning (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"assignments": [{"worker": "<name>", "machine": "<name>", "hours": <number>}]}

## Steps

1. Read the workers (with rate), the machines (with capacity_hours), total demand_hours, and delay_hours.
2. Usable hours = demand_hours + delay_hours.
3. Assign workers to machines, filling each machine up to its capacity_hours.
4. Do not exceed any machine's capacity_hours. Do not invent names.
5. Output the JSON.

## Traps

- Do not wrap output in ``` fences.
- Do not add keys beyond assignments/worker/machine/hours.
- Do not use worker or machine names that are not in the input.

## Example

Input: workers Ana (rate 4), Ben (rate 2); machine M1 capacity 8; demand 6; delay 1.
Output: {"assignments": [{"worker": "Ana", "machine": "M1", "hours": 4}, {"worker": "Ben", "machine": "M1", "hours": 2}]}
