---
name: s0218
description: Report milestone status and deliverable completion from a project status extract.
---

# Monitor Project Milestones and Deliverables (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"project_name": "<project name>", "as_of_date": "<YYYY-MM-DD>", "milestones": [{"milestone_name": "<name>", "status": "<on_time|late|pending>", "deliverable_name": "<name>", "deliverable_complete": <true|false>}]}

No markdown fences. No extra prose.

## Steps

1. Copy project_name exactly as written, keeping its original capitalization.
2. Copy as_of_date as YYYY-MM-DD.
3. For each milestone, in input order, copy milestone_name and deliverable_name exactly as written.
4. Set status by these exact rules:
   - If actual_date is none, status is pending (even if the planned date has passed).
   - If actual_date is a date and it is on or before planned_date, status is on_time.
   - If actual_date is a date and it is after planned_date, status is late.
5. Set deliverable_complete to true only if the deliverable status is complete; otherwise false. Note that in_progress and not_started are both false.
6. Do not drop any milestone. Do not reorder milestones.

## Traps (Do Not Do These)

- Do not call a milestone on_time just because it is not yet late; pending means actual_date is none.
- Do not mark a milestone on_time when actual_date is later than planned_date by even one day.
- Do not write deliverable_complete as the string "true"; use the JSON boolean.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Project: Harbor Supply Co Migration. Status as of 2026-03-10.
Milestone "Requirements signoff" planned 2026-02-01, actual 2026-02-03, deliverable "Requirements document" complete.
Milestone "Vendor integration" planned 2026-03-01, actual none, deliverable "Integration report" in progress.
Output:
{"project_name": "Harbor Supply Co Migration", "as_of_date": "2026-03-10", "milestones": [{"milestone_name": "Requirements signoff", "status": "late", "deliverable_name": "Requirements document", "deliverable_complete": true}, {"milestone_name": "Vendor integration", "status": "pending", "deliverable_name": "Integration report", "deliverable_complete": false}]}
