---
name: s1170
description: Turn a weekly office work packet (roster, closure date, work queue) into an issued schedule with duty assignments, internal deadlines and a load check, as one JSON object.
---

# Office Work Schedule and Duty Assignments (Project 90, <= 3B Tier)

You are the supervisor. You assign every task to one staff member, set dates, and check each person's load.
Follow the steps in order. Do the arithmetic exactly as written.

## Output Format

One JSON object only. No ``` fences, no extra words.

{"issue_date": "YYYY-MM-DD",
 "assignments": [{"task_name": "...", "staff_no": 1, "start_date": "YYYY-MM-DD", "finish_date": "YYYY-MM-DD", "internal_deadline": "YYYY-MM-DD", "status": "on_track"}],
 "staff_load": [{"name": "...", "work_days": 4, "week_hours": 24, "assigned_hours": 8, "status": "fits_week"}]}

- assignments: one entry per task, in the ORDER THE QUEUE LISTS THEM (not the scheduling order).
- staff_load: one entry per staff member, in roster order.
- Copy task names and staff names character for character (capitals, hyphens, digits).
- staff_no is the roster position: first roster row = 1, second = 2, ...
- Dates are YYYY-MM-DD. Numbers are plain integers.

## Steps

1. Roster: number the staff 1, 2, 3 ... in listed order. Note each person's skill, hours per day, day off.
   Skill words: data entry/keying = data_entry; records/filing = records; front desk/customer calls = customer_desk; billing/invoicing = billing.
2. Issue date = the Friday before the week start (week start Monday minus 3 days).
3. Work days of a person: Monday to Friday, every week, EXCEPT the office closed date and EXCEPT their day off weekday.
   Write each person's work dates in order from the week start, for two weeks (use the next Monday for week two; the day off repeats; the closed date happens only once).
4. Scheduling order: sort the tasks by due date, earliest first. Same due date: the task listed first in the queue goes first.
5. Keep a tally USED for each person, starting at 0 hours.
6. For each task, in scheduling order:
   a. Candidates = staff whose skill equals the task skill. (If nobody matches, every staff member is a candidate.)
   b. For each candidate: finish day number = (USED + task hours - 1) // hours_per_day  (whole-number division, drop the remainder).
      The candidate's finish date = the work date with that number, where the first work date is number 0.
   c. Pick the candidate with the EARLIEST finish date. Tie: the lower roster number.
   d. Start day number = USED // hours_per_day. Start date = work date with that number.
   e. Add the task hours to that person's USED.
7. Internal deadline = the last open weekday strictly before the due date. Go back one day; skip Saturday, Sunday and the office closed date.
8. Task status (compare dates):
   - on_track: finish date is on or before the internal deadline.
   - at_risk: finish date is after the internal deadline but on or before the due date.
   - late: finish date is after the due date.
9. Staff load:
   - work_days = how many of the 5 days of the FIRST week (Mon-Fri) are work days for the person.
   - week_hours = work_days x hours_per_day.
   - assigned_hours = final USED of the person (all their tasks, even those finishing next week).
   - status: fits_week when assigned_hours <= week_hours (equal counts as fits_week). spills_over only when assigned_hours is MORE than week_hours.
10. Write the JSON. Check: one assignment per task, one staff_load per person, every date is a weekday.

## Traps (Do Not Do These)

- Do not give a task to someone with a different skill.
- Do not schedule anyone on the closed date or on their day off.
- Do not put assignments in scheduling order; use queue order.
- Do not forget the number is USED // hours_per_day, not a division with decimals.
- Do not wrap the JSON in fences. Do not add fields or comments.

## Example

Input:
Claims Intake Desk - week of 2026-03-02. Office closed Wed 2026-03-04 (staff training).
Roster: 1 Marisol Vega, data entry, 6 h/day, no day off | 2 Dev Okafor, keying, 4 h/day, off Fri | 3 Lina Brandt, records, 8 h/day, off Mon
Queue:
1 Month-end invoice batch - keying - 12 h - due 2026-03-06
2 Archive box 14 re-file - filing - 12 h - due 2026-03-05
3 Vendor form keying - data entry - 8 h - due 2026-03-05
4 Audit folder labels - records - 14 h - due 2026-03-06

Work:
- Issue date: 2026-02-27.
- Marisol work dates: 03-02, 03-03, 03-05, 03-06, 03-09 ... Dev: 03-02, 03-03, 03-05, 03-09 ... Lina: 03-03, 03-05, 03-06, 03-10 ...
- Scheduling order: task 2 (Thu, first), task 3 (Thu), task 1 (Fri, first), task 4 (Fri).
- Task 2 records: only Lina. USED 0: start 0//8=0 -> 03-03; finish (0+12-1)//8=1 -> 03-05. USED Lina = 12. Internal deadline: 03-04 is closed, so 03-03. Finish 03-05 is after 03-03 but not after due 03-05: at_risk.
- Task 3 data_entry 8 h: Marisol finish (7)//6=1 -> 03-03; Dev finish (7)//4=1 -> 03-03. Tie: lower number = Marisol (1). Start 0 -> 03-02. USED Marisol = 8. Internal 03-03: on_track.
- Task 1 data_entry 12 h: Marisol finish (8+12-1)//6=3 -> 03-06; Dev finish (11)//4=2 -> 03-05. Dev is earlier: staff 2. Start 0 -> 03-02. USED Dev = 12. Internal 03-05: on_track.
- Task 4 records 14 h: Lina USED 12: start 12//8=1 -> 03-05; finish (12+14-1)//8=3 -> 03-10. Internal 03-05, due 03-06, finish after due: late. USED Lina = 26.
- Load: Marisol 4 days, 24 h, assigned 8, fits_week. Dev 3 days (Fri off, Wed closed), 12 h, assigned 12, fits_week (equal). Lina 3 days, 24 h, assigned 26, spills_over.

Output:
{"issue_date": "2026-02-27", "assignments": [{"task_name": "Month-end invoice batch", "staff_no": 2, "start_date": "2026-03-02", "finish_date": "2026-03-05", "internal_deadline": "2026-03-05", "status": "on_track"}, {"task_name": "Archive box 14 re-file", "staff_no": 3, "start_date": "2026-03-03", "finish_date": "2026-03-05", "internal_deadline": "2026-03-03", "status": "at_risk"}, {"task_name": "Vendor form keying", "staff_no": 1, "start_date": "2026-03-02", "finish_date": "2026-03-03", "internal_deadline": "2026-03-03", "status": "on_track"}, {"task_name": "Audit folder labels", "staff_no": 3, "start_date": "2026-03-05", "finish_date": "2026-03-10", "internal_deadline": "2026-03-05", "status": "late"}], "staff_load": [{"name": "Marisol Vega", "work_days": 4, "week_hours": 24, "assigned_hours": 8, "status": "fits_week"}, {"name": "Dev Okafor", "work_days": 3, "week_hours": 12, "assigned_hours": 12, "status": "fits_week"}, {"name": "Lina Brandt", "work_days": 3, "week_hours": 24, "assigned_hours": 26, "status": "spills_over"}]}
