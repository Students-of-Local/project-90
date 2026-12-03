---
name: s0408
description: Read a shift planning packet (operator performance, machine capacity and downtime, job schedule) and decide for each job whether the planned operator can finish in time, a better operator is needed, or the job must be rescheduled.
---

# Shift Work-Assignment Check (Project 90, <= 3B Tier)

The input is a planning packet with three parts:
1. Operator roster: each operator's performance as a percent of the standard rate.
2. Machine sheet: capacity in units per hour and expected downtime (minutes).
3. Production schedule: job number, machine, assigned operator, quantity, due hours after shift start.

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"jobs":[{"job_id":"J-1","required_minutes":0,"available_minutes":0,"decision":"run_as_planned"}]}

- One entry per scheduled job, in the same order as the schedule.
- `job_id`: copy the job number character for character.
- `required_minutes`, `available_minutes`: whole numbers (no decimals, no quotes).
- `decision`: exactly one of `run_as_planned`, `reassign_to_top_worker`, `reschedule`.

## Steps

1. From the roster, write each operator's percent. Find the TOP percent: the highest number among ALL operators on the roster (even operators with no job).
2. Take the first job. Find its operator's percent, its machine's capacity per hour, and the machine's downtime minutes.
3. Effective rate = capacity x percent / 100 (units per hour).
4. required_minutes = quantity x 60 / rate. ALWAYS round UP to the next whole minute (333.01 becomes 334, 333.0 stays 333).
5. available_minutes = due_hours x 60 - downtime minutes. If this is below 0, write 0.
6. Decide:
   - required_minutes <= available_minutes: `run_as_planned`.
   - Otherwise repeat steps 3-4 using the TOP percent instead of the operator's percent (same machine, same quantity). If that result <= available_minutes: `reassign_to_top_worker`.
   - Otherwise: `reschedule`.
7. required_minutes in the output is always the one for the operator named on the schedule (step 4), even when you reassign or reschedule.
8. Repeat for every job. Do not skip, merge or reorder jobs.

## Traps (Do Not Do These)

- `reassign_to_top_worker` only means: the planned operator is too slow but the top-rated operator would be fast enough. Use `reschedule` if even the top-rated operator is too slow.
- Do not round down or to nearest. Always round UP.
- Quantities like `1,200` are 1200: drop the comma and keep every digit (`2,400` is 2400).
- Downtime belongs to the machine on the job's line, not to the operator.
- Keep names and ids exactly as written (`Harbor Lindqvist`, `WO-88105`, `CNC-04`).
- Use whole minutes: 6 hours = 360 minutes.
- Do not add fields. Do not wrap the answer in ``` fences.

## Example

Input:
SHIFT PLANNING PACKET - Press and Machining Cell
Operator performance (4-week avg, % of standard): Dana Whitlock 90%; Priya Raman 110%; Marcus Ode 85%
Machine sheet:
  CNC-04  rated 60 units/hr  expected downtime today: 30 min (tool change)
  PRS-12  rated 120 units/hr  expected downtime today: 0 min
Schedule (due = hours after shift start):
  J-2417  CNC-04  Dana Whitlock  qty 300  due 6
  J-2418  PRS-12  Priya Raman  qty 500  due 4
  J-2419  CNC-04  Marcus Ode  qty 400  due 3

Work:
TOP percent = 110.
J-2417: rate 60 x 90 / 100 = 54/hr. 300 x 60 / 54 = 333.33, up to 334. Available 6 x 60 - 30 = 330. 334 > 330. Top: rate 66/hr, 300 x 60 / 66 = 272.7, up to 273 <= 330. So `reassign_to_top_worker`.
J-2418: rate 120 x 110 / 100 = 132/hr. 500 x 60 / 132 = 227.27, up to 228. Available 4 x 60 - 0 = 240. 228 <= 240, so `run_as_planned`.
J-2419: rate 60 x 85 / 100 = 51/hr. 400 x 60 / 51 = 470.6, up to 471. Available 3 x 60 - 30 = 150. Top: rate 66/hr, 400 x 60 / 66 = 363.6, up to 364 > 150. So `reschedule`.

Output:
{"jobs":[{"job_id":"J-2417","required_minutes":334,"available_minutes":330,"decision":"reassign_to_top_worker"},{"job_id":"J-2418","required_minutes":228,"available_minutes":240,"decision":"run_as_planned"},{"job_id":"J-2419","required_minutes":471,"available_minutes":150,"decision":"reschedule"}]}
