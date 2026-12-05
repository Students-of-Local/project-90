---
name: s1345
description: Turn a tower installation project work log into a structured status report (project id, phase, percent complete, milestones, schedule variance, next action).
---

# Project Status Report (Project 90, <= 3B Tier)

## Output Format

Output ONE JSON object with exactly these keys, in this order, and nothing else. No markdown fences, no prose.

{"project_id": "...", "site_name": "...", "phase": "...", "percent_complete": 0.0, "milestones_done": 0, "milestones_total": 0, "schedule_variance_days": 0, "schedule_status": "...", "next_action": "..."}

## Steps

1. Copy project_id and site_name character for character, keeping the original capitalization. Do not change or shorten them.
2. Set phase to the enum value whose rule matches the log: survey, civil, erection, antenna_mount, or commissioning.
3. Read the milestone counts. milestones_total is the number of milestones in the plan. milestones_done is the number marked done. Remove thousands separators but keep every digit.
4. percent_complete = milestones_done * 100 / milestones_total, rounded to 1 decimal place.
5. schedule_variance_days = planned_days minus actual_days. A positive number means ahead of schedule.
6. schedule_status: "ahead" if variance is greater than 0; "on_schedule" only if variance is exactly 0; "behind" if variance is less than 0. Note: "on_schedule" holds only when the variance equals zero, not when it is merely small.
7. next_action:
   - If milestones_done equals milestones_total and phase is commissioning: "close_out_milestones".
   - If milestones_done equals milestones_total otherwise: "proceed_next_phase".
   - Otherwise, if schedule_status is "behind": "escalate_delay".
   - Otherwise: "await_inspection".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed.
- Do not change the capitalization of project_id or site_name ("Harbor Supply Co Yard" stays exactly that).
- Do not write numbers as strings; percent_complete and counts are JSON numbers.

## Examples

### Example 1
Input: Project PRJ-4471-TW at Ridgeback Site 7 is in the erection phase. Plan: 42 days, actual elapsed 45 days. Milestones: 6 of 10 complete.
Output:
{"project_id": "PRJ-4471-TW", "site_name": "Ridgeback Site 7", "phase": "erection", "percent_complete": 60.0, "milestones_done": 6, "milestones_total": 10, "schedule_variance_days": -3, "schedule_status": "behind", "next_action": "escalate_delay"}

### Example 2
Input: Project PRJ-1180-CL at Harbor Supply Co Yard is in commissioning. Plan 20 days, actual 18 days. Milestones: 8 of 8 complete.
Output:
{"project_id": "PRJ-1180-CL", "site_name": "Harbor Supply Co Yard", "phase": "commissioning", "percent_complete": 100.0, "milestones_done": 8, "milestones_total": 8, "schedule_variance_days": 2, "schedule_status": "ahead", "next_action": "close_out_milestones"}
