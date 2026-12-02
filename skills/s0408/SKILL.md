---
name: s0408
description: Plan work assignments by matching worker performance to machine capacity under the production schedule and delay status.
---

# Work Assignment Planning (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object, no fences, no prose:

{"assignments": [{"worker": "<name>", "machine": "<name>", "units": <int>, "status": "<on_schedule|at_risk|delayed>"}], "total_units": <int>}

## Steps

1. Read each worker's units_per_shift and each machine's capacity_units.
2. Assign workers to machines in input order: worker i goes to machine i.
3. units = min(worker units_per_shift, machine capacity_units).
4. status: if delay_status is "none" then "on_schedule"; if "minor" then "at_risk"; if "major" then "delayed".
5. total_units = sum of all units.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent workers or machines.
- Do not exceed a machine's capacity_units.

## Examples

### Example 1
Input: workers Alder 40, Birch 32; machines M1 50, M2 30; delay minor.
Output:
{"assignments": [{"worker": "Alder", "machine": "M1", "units": 40, "status": "at_risk"}, {"worker": "Birch", "machine": "M2", "units": 30, "status": "at_risk"}], "total_units": 70}
