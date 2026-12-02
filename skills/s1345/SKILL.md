---
name: s1345
description: Complete a project status report for a radio, cellular or tower installation job from a status log.
---

# Project Status Report (s1345)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:
{"project_id": "<copied>", "site": "<copied>", "percent_complete": <number>, "milestones_completed": <integer>, "milestones_total": <integer>, "status": "<enum>"}

## Steps

1. Copy project_id and site exactly, with original capitalization, from the log.
2. Copy percent_complete as the number stated (drop the % sign).
3. Copy milestones_completed and milestones_total as integers. Remove thousands separators and keep every digit.
4. Set status from the schedule wording: "complete" or "closed out" -> complete; "delayed" or "behind schedule" -> delayed; "at risk" or "slipping" -> at_risk; "on track" or "on schedule" -> on_track.

## Traps

- Do not wrap output in ``` fences.
- Do not change capitalization of site names (for example keep "Ridgeline Tower 12").
- status "complete" applies only when the log says complete or closed out, even if percent is 100.

## Example

Input: Project PRJ-4471 at Ridgeline Tower 12: 7 of 10 milestones done, 70% complete, on track.
Output: {"project_id": "PRJ-4471", "site": "Ridgeline Tower 12", "percent_complete": 70, "milestones_completed": 7, "milestones_total": 10, "status": "on_track"}
