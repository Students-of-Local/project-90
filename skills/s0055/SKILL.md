---
name: s0055
description: Schedule a research subject's clinic visits, procedures and inpatient stays from the protocol visit windows and site closed dates, and output JSON.
---

# Subject Visit Scheduling (Project 90, <= 3B Tier)

You get a baseline date, a protocol schedule (visit name, type, target day, window, nights) and site closed dates. You output one JSON object. No ``` fences, no extra words.

## Output Format

{"subject_id": "S-1042", "visits": [{"name": "Week 4 Clinic Visit", "visit_type": "clinic_visit", "scheduled_date": "2026-03-31", "window_open": "2026-03-27", "window_close": "2026-04-02", "end_date": "2026-03-31", "status": "moved_within_window"}]}

One object in "visits" for EVERY schedule row, in the same order as the input.
All dates are YYYY-MM-DD with leading zeros.

## Steps (do them for each visit, in order)

1. Copy subject_id and each visit name character for character (keep capital letters, e.g. `Week 4 Clinic Visit`).
2. visit_type: "clinic visit" or "outpatient visit" -> `clinic_visit`; "procedure" -> `procedure`; "inpatient stay" or "admission" -> `inpatient_stay`.
3. Target date = baseline date + day. Day 0 is the baseline date itself (Day 0 = baseline, Day 1 = next calendar day).
4. window_open = target date - window_before days. window_close = target date + window_after days. Ignore closed dates for these two.
5. Pick scheduled_date. A date is "closed" only if it is in the closed-dates list. Try in this order and take the first one that is NOT closed:
   a. the target date itself;
   b. target+1, target+2, ... up to window_close (later days first);
   c. target-1, target-2, ... down to window_open.
6. status:
   - `on_target` = scheduled_date is the target date.
   - `moved_within_window` = target was closed and another open date in the window was used.
   - `no_open_day` = every date in the window is closed; then scheduled_date = target date.
7. end_date: for `inpatient_stay`, end_date = scheduled_date + nights (the discharge date). For `clinic_visit` and `procedure`, end_date = scheduled_date.
8. Re-read: window_open <= scheduled_date <= window_close, and end_date >= scheduled_date.

## How to add days to a date (count carefully)

Days in month: Jan 31, Feb 28 (29 only in 2028), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.
- Add days one month at a time: days left in this month = month length - day number. If N is bigger than that, subtract it from N, move to day 1 of the next month (that step costs 1 day), and continue.
- Example: 2026-03-02 + 30: 31-2 = 29 days to reach 03-31; 1 more is 04-01. So 2026-04-01.
- Past December 31 the year goes up by 1 and the month becomes 01.
- To subtract, go backwards the same way (day 1 minus 1 = last day of previous month).

## Traps (Do Not Do These)

- Do not count baseline as Day 1: Day 0 = baseline date.
- Do not treat weekends as closed. Only listed closed dates are closed.
- Do not drop or reorder visits. Do not add fields.
- Do not lower-case names or add words to them.
- Do not move a visit that is on an open date.
- A window of 0 means window_open = window_close = target date.

## Worked Example

Input:
ENROLLMENT RECORD: Subject S-1042, baseline (Day 0) 2026-03-02.
SITE CALENDAR - closed: 2026-03-30 (maintenance), 2026-04-03 (holiday).
SCHEDULE OF ASSESSMENTS:
Visit | Type | Day | Window | Nights
Week 4 Clinic Visit | clinic visit | 28 | -3/+3 | 0
Liver Biopsy | procedure | 32 | -2/+2 | 0
Observation Stay | inpatient stay | 56 | -1/+1 | 2

Work:
- Week 4 Clinic Visit: 03-02 + 28 = 2026-03-30 (closed). Window 03-27 to 04-02. Try 03-31: open. Scheduled 2026-03-31, moved_within_window, end 2026-03-31.
- Liver Biopsy: 03-02 + 32 = 2026-04-03 (closed). Window 04-01 to 04-05. Try 04-04: open. Scheduled 2026-04-04, moved_within_window.
- Observation Stay: 03-02 + 56 = 2026-04-27 (open). Window 04-26 to 04-28. on_target. end = 04-27 + 2 = 2026-04-29.

Output:
{"subject_id": "S-1042", "visits": [{"name": "Week 4 Clinic Visit", "visit_type": "clinic_visit", "scheduled_date": "2026-03-31", "window_open": "2026-03-27", "window_close": "2026-04-02", "end_date": "2026-03-31", "status": "moved_within_window"}, {"name": "Liver Biopsy", "visit_type": "procedure", "scheduled_date": "2026-04-04", "window_open": "2026-04-01", "window_close": "2026-04-05", "end_date": "2026-04-04", "status": "moved_within_window"}, {"name": "Observation Stay", "visit_type": "inpatient_stay", "scheduled_date": "2026-04-27", "window_open": "2026-04-26", "window_close": "2026-04-28", "end_date": "2026-04-29", "status": "on_target"}]}
