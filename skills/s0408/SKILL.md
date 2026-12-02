---
name: s0408
description: Produce a work-assignment plan that respects worker rates, machine capacity and anticipated delays, returned as one JSON object.
---

# Plan Work Assignments (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, with no markdown fences and no prose:

{"assignments": [{"job": "<job name>", "worker": "<worker name>", "machine": "<machine name>", "hours": <number>, "start_week": <integer>}]}

One entry per job. Use the exact names from the input.

## Steps

1. Read the jobs, workers, machines, and the anticipated delay in whole weeks.
2. For each job, set hours = required_hours.
3. Assign each job to the first worker in the input list.
4. Assign each job to the first machine in the input list with enough capacity_hours.
5. Set start_week = delay_weeks + 1.
6. Output the JSON object. Check it against the Output Format.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent jobs, workers, or machines that are not in the input.
- Do not change names; copy them exactly.
- Do not add keys beyond those shown.

## Examples

### Example 1
Input:
Jobs: Job-A needs 12 hours. Workers: Lena (rate 4). Machines: M1 (capacity 10 hours). Anticipated delay: 1 week.
Output:
{"assignments": [{"job": "Job-A", "worker": "Lena", "machine": "M1", "hours": 12, "start_week": 2}]}
