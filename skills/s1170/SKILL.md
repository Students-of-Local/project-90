---
name: s1170
description: Prepare a work schedule, task deadlines and duty assignments for office staff from a staffing brief.
---

# Office Work Schedules, Deadlines and Duty Assignments (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no markdown fences, no prose:

{"schedule": [{"name": "...", "shift_hours": 8.0}], "assignments": [{"title": "...", "due_date": "YYYY-MM-DD", "hours_needed": 6.5, "priority": "high", "days_until_due": 5}]}

## Steps

1. Read the staff list. For each staff member, copy the name exactly as written, including capitalization.
2. Compute shift_hours = (shift_end - shift_start) in hours. 08:30 to 16:30 is 8.0.
3. For each task, copy the title exactly. Copy due_date as YYYY-MM-DD. Copy hours_needed as a number.
4. Copy priority from the brief, one of high, normal, low. "urgent" or "high priority" means high; "standard" or "normal priority" means normal; "low priority" or "when time allows" means low.
5. days_until_due = number of calendar days from the reference date in the brief to due_date. If no reference date is given, use the earliest date among the tasks as day 0 of the planning window.
6. Keep the order of the staff list and the order of the tasks as written in the brief.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names or titles. "Quarterly Vendor Reconciliation" stays as written.
- Do not invent staff or tasks that are not in the brief.
- Do not convert hours to minutes; hours_needed is decimal hours.
- A priority value must be exactly high, normal or low.

## Examples

### Example 1
Input: Staff: Ilse Marrow 08:30-16:30; Tomas Abel 09:00-17:00. Task: Quarterly Vendor Reconciliation, due 2026-03-20, 6.5 hours, high priority.
Output:
{"schedule": [{"name": "Ilse Marrow", "shift_hours": 8.0}, {"name": "Tomas Abel", "shift_hours": 8.0}], "assignments": [{"title": "Quarterly Vendor Reconciliation", "due_date": "2026-03-20", "hours_needed": 6.5, "priority": "high", "days_until_due": 0}]}
