---
name: s0218
description: Read a project milestone and deliverable tracker and output a JSON status for every item, exception counts and a red/amber/green flag.
---

# Monitor Milestones and Deliverables (Project 90, <= 3B Tier)

Input: a tracker with a project name, a report date, a look-ahead end date, and one row per milestone or deliverable (due date, status, finish date, percent complete).
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"project": "<name>", "items": [{"id": "<id>", "status": "<status>"}], "overdue_count": 0, "slipping_count": 0, "at_risk_count": 0, "overall": "<red|amber|green>"}

- project: copy the project name character for character (keep capital letters, e.g. `Harbor Supply Co Dock Scheduling`). Leave out words like `Project:` or dates.
- items: one entry for EVERY row (milestones AND deliverables), in the same order as the tracker. Never skip or reorder.
- id: copy the row id exactly (`M1`, `D-04`).

## Steps

1. Write down the report date and the look-ahead end date.
2. For each row note: due date, whether it is complete or open, finish date (actual if complete, forecast if open), percent complete.
   - complete = Complete, Completed, Accepted, Delivered, Signed off.
   - open = everything else (Not started, In progress, Pending, Blocked).
3. Compare dates as YYYY-MM-DD: first the year, then the month, then the day. Smaller = earlier.
4. Give each row ONE status. Use the FIRST rule that fits, in this order:
   - Row is complete and finish date <= due date -> `done_on_time` (finishing ON the due date is on time).
   - Row is complete and finish date > due date -> `done_late`.
   - Row is open and due date < report date -> `overdue` (due date equal to the report date is NOT overdue).
   - Row is open and finish (forecast) date > due date -> `slipping`.
   - Row is open, due date <= look-ahead end date, and percent complete < 50 -> `at_risk`.
   - Any other open row -> `on_track`.
   Note: `at_risk` here is a strict rule (forecast still meets due date, due inside the look-ahead window, under 50% done); it does not mean any worry.
5. Count rows: overdue_count = rows with `overdue`; slipping_count = rows with `slipping`; at_risk_count = rows with `at_risk`.
6. overall:
   - `red` if overdue_count is 1 or more.
   - else `amber` if slipping_count + at_risk_count is 1 or more.
   - else `green`.
   `done_late` rows never change the counts or overall.
7. Re-read: number of items equals number of tracker rows; counts equal your statuses; output is JSON only.

## Traps (Do Not Do These)

- Do not wrap the answer in ``` fences or add explanation.
- Do not drop deliverables or milestones; list every row.
- Do not use any status word other than the six above.
- Do not call an item overdue just because forecast is late; overdue needs due date before the report date AND an open row.
- Complete rows are never overdue, slipping or at_risk.
- Numbers in counts are plain integers (`2`, not `"2"`).

## Example 1

Input:
PROJECT STATUS TRACKER - Harbor Supply Co Dock Scheduling
Report date: 2025-03-14 | Look-ahead through: 2025-03-28
ID | Item | Type | Due | Status | Finish (actual/forecast) | % done
M1 | Charter approved | Milestone | 2025-02-10 | Complete | 2025-02-10 | 100%
D1 | Requirements doc | Deliverable | 2025-03-07 | In progress | 2025-03-20 | 70%
D2 | Test plan | Deliverable | 2025-03-25 | In progress | 2025-04-02 | 30%
M2 | Pilot start | Milestone | 2025-03-28 | In progress | 2025-03-28 | 20%
M3 | Rollout | Milestone | 2025-06-01 | Not started | 2025-06-01 | 0%
M4 | Vendor selected | Milestone | 2025-02-28 | Complete | 2025-03-03 | 100%

Reasoning: M1 finish = due -> done_on_time. D1 open, due 03-07 before 03-14 -> overdue. D2 open, due 03-25 not before report, forecast 04-02 after due -> slipping. M2 forecast = due, due 03-28 <= 03-28, 20 < 50 -> at_risk. M3 due 06-01 is after look-ahead end -> on_track. M4 finish 03-03 after due 02-28 -> done_late. One overdue -> red.

Output:
{"project": "Harbor Supply Co Dock Scheduling", "items": [{"id": "M1", "status": "done_on_time"}, {"id": "D1", "status": "overdue"}, {"id": "D2", "status": "slipping"}, {"id": "M2", "status": "at_risk"}, {"id": "M3", "status": "on_track"}, {"id": "M4", "status": "done_late"}], "overdue_count": 1, "slipping_count": 1, "at_risk_count": 1, "overall": "red"}

## Example 2

Input:
Quillon Depot Fit-Out - weekly deliverables log (as of 2025-09-02, look-ahead to 2025-09-16)
D-01 Floor plan drawings, deliverable, due 2025-08-20, Accepted, finished 2025-08-19, 100%
M-01 Permit issued, milestone, due 2025-09-02, Pending, forecast 2025-09-02, 90%
M-02 Shelving installed, milestone, due 2025-10-14, Not started, forecast 2025-10-14, 5%

Reasoning: D-01 finished before due -> done_on_time. M-01 due equals report date, so not overdue; forecast = due; 90 is not below 50 -> on_track. M-02 due after look-ahead end -> on_track. No exceptions -> green.

Output:
{"project": "Quillon Depot Fit-Out", "items": [{"id": "D-01", "status": "done_on_time"}, {"id": "M-01", "status": "on_track"}, {"id": "M-02", "status": "on_track"}], "overdue_count": 0, "slipping_count": 0, "at_risk_count": 0, "overall": "green"}

If a FIX: line comes back, change only what it names and answer with the full JSON again.
