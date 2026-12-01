---
name: s0218
description: Summarize project milestone and deliverable status from a status record as strict JSON.
---

# Monitor Project Milestones and Deliverables (Project 90, <= 3B Tier)

## Input
A status record lists milestones. Each milestone has: name, planned date (YYYY-MM-DD), actual date (YYYY-MM-DD or empty), and a deliverable status word.

## Output Format
Reply with ONLY one JSON object. No markdown fences. No prose.

{"milestones": [{"name": "<name>", "status": "<status>", "days_late": <int>}], "overall_status": "<status>", "late_count": <int>}

## Steps
1. For each milestone, copy its name exactly.
2. days_late = actual date minus planned date in days. If actual is empty, days_late = 0. If actual is earlier than planned, days_late = 0.
3. status:
   - If the deliverable status word is "complete" or "done", status = "complete".
   - Else if days_late > 0, status = "late".
   - Else if days_late == 0 and deliverable status is "at risk" or "blocked", status = "at_risk".
   - Else status = "on_track".
4. late_count = number of milestones with status "late".
5. overall_status:
   - "late" if late_count >= 2.
   - "at_risk" if late_count == 1 or any milestone has status "at_risk".
   - "on_track" otherwise.
6. Keep milestone order exactly as in the input.

## Traps (Do Not Do These)
- Do not wrap output in ``` fences.
- Do not add fields not listed in the format.
- Do not output negative days_late.
- Do not change milestone names.

## Example
Input:
Milestone: Design sign-off | planned 2024-03-01 | actual 2024-03-04 | deliverable: done
Milestone: Build complete | planned 2024-04-01 | actual | deliverable: in progress

Output:
{"milestones": [{"name": "Design sign-off", "status": "complete", "days_late": 3}, {"name": "Build complete", "status": "on_track", "days_late": 0}], "overall_status": "at_risk", "late_count": 0}
