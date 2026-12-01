---
name: s0218
description: Report milestone schedule status and on-time/late counts from a project status note.
---

# Monitor Project Milestones (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with keys in this order: project, milestones, on_time_count, late_count.
Each milestone is {"name": <name>, "status": "on_time" or "late"}.
No markdown fences, no prose.

## Steps

1. Copy the project name exactly.
2. For each milestone, in the order listed, copy its name exactly.
3. Set status to "on_time" if the note says it was delivered on or before its planned date (phrases: "on or before", "on time").
4. Set status to "late" if the note says it came after the planned date (phrases: "after the planned", "late").
5. Count on_time and late milestones. Both counts are integers.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add milestones that are not in the note.
- Do not reorder milestones.
- Counts are numbers, not strings.

## Examples

### Example 1
Input:
Project: Harbor Upgrade. Design sign-off was delivered on or before its planned date. Pilot build came after the planned date.
Output:
{"project": "Harbor Upgrade", "milestones": [{"name": "Design sign-off", "status": "on_time"}, {"name": "Pilot build", "status": "late"}], "on_time_count": 1, "late_count": 1}
