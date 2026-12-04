---
name: s1170
description: Turn a staffing brief into a schedule of duty assignments with deadlines and total scheduled hours for office staff.
---

# Office Work Schedule and Duty Assignment (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"assignments": [{"staff_member": "...", "duty": "...", "shift": "...", "deadline": "YYYY-MM-DD", "priority": "..."}], "schedule_hours_total": 0}

## Steps

1. Read the brief. Find every staff member, duty, shift, deadline and priority.
2. For each duty, make one assignment object. Do not merge duties.
3. Copy staff names and duty names exactly as written, with the original capitalization.
4. shift must be one of: morning, afternoon, evening, full_day. Map "AM shift" to morning, "PM shift" to afternoon, "all day" to full_day.
5. deadline must be YYYY-MM-DD. Keep the date as written.
6. priority must be one of: high, normal, low. "urgent" means high. "standard" means normal.
7. schedule_hours_total is the sum of the scheduled hours for all duties. Remove thousands separators but keep every digit (233,000 becomes 233000).
8. Check that every duty in the brief appears exactly once.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent staff members, duties or dates.
- Do not drop a duty because it is low priority.
- Do not change capitalization of names: "Ilse Varga" stays "Ilse Varga".

## Examples

### Example 1
Input: Ilse Varga handles Quarterly invoice filing on the morning shift, due 2026-04-10, 6 hours, high priority. Tomas Reyne does Mail sorting in the afternoon, due 2026-04-08, 3 hours, low priority.
Output:
{"assignments": [{"staff_member": "Ilse Varga", "duty": "Quarterly invoice filing", "shift": "morning", "deadline": "2026-04-10", "priority": "high"}, {"staff_member": "Tomas Reyne", "duty": "Mail sorting", "shift": "afternoon", "deadline": "2026-04-08", "priority": "low"}], "schedule_hours_total": 9}
