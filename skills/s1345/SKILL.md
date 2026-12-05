---
name: s1345
description: Turn raw tower installation field notes into a structured project status report with completion figures and open items.
---

# Project Status and Progress Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"project_id": "...", "project_name": "...", "site_name": "...", "report_date": "YYYY-MM-DD", "overall_percent_complete": N, "milestones": [{"name": "...", "status": "...", "percent_complete": N}], "open_items": ["..."]}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy project_id, project_name and site_name character for character, with their original capitalization.
2. Copy the report date and write it as YYYY-MM-DD.
3. For each milestone, copy its name exactly and classify its status using the cue words:
   - complete: done, complete, closed out
   - in_progress: in progress, underway, ongoing
   - not_started: not started, pending start, queued
   - blocked: blocked, on hold, waiting on parts
4. Copy each milestone's percent complete as a number (drop the % sign).
5. overall_percent_complete is the arithmetic mean of the milestone percentages, rounded to one decimal place. If there are no milestones, use 0.
6. Copy each open item exactly as written. If there are none, use an empty list.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent milestones, items or dates that are not in the input.
- Do not drop a milestone because its percent is 0.
- Keep every digit when a number has thousands separators.

## Examples

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer).

Input:
Project PRJ-2210 "Marrowgate Backhaul" at site Fenwick Crest Tower 5. Status date 2026-04-02.
- Site survey: done, 100%.
- Mast erection: in progress, 60%.
- Radio commissioning: not started, 0%.
Open: Awaiting crane booking.

Output:
{"project_id": "PRJ-2210", "project_name": "Marrowgate Backhaul", "site_name": "Fenwick Crest Tower 5", "report_date": "2026-04-02", "overall_percent_complete": 53.3, "milestones": [{"name": "Site survey", "status": "complete", "percent_complete": 100}, {"name": "Mast erection", "status": "in_progress", "percent_complete": 60}, {"name": "Radio commissioning", "status": "not_started", "percent_complete": 0}], "open_items": ["Awaiting crane booking"]}
