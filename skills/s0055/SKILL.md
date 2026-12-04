---
name: s0055
description: Book a research subject's clinic visits, procedures and inpatient stays on real dates inside the protocol windows, and output one JSON object.
---

# Schedule Subject Visits per Protocol (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no other words.

{"subject_id": "S-1042", "visits": [ {"visit_name": "...", "visit_type": "...", "target_date": "YYYY-MM-DD", "window_open": "YYYY-MM-DD", "window_close": "YYYY-MM-DD", "scheduled_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD", "status": "..."} ], "unplaced_count": 0}

- One entry in "visits" for every schedule row, in the same order as the input.
- subject_id and visit_name: copy character for character (same capitals, spaces, hyphens).
- visit_type is one of: clinic_visit, procedure, inpatient_stay.
  ("clinic visit"/"outpatient visit" = clinic_visit; "procedure" = procedure; "inpatient stay" = inpatient_stay.)
- status is one of: on_target, moved_within_window, no_open_day (rules below).
- All dates are YYYY-MM-DD.

## Facts to read from the input

- subject id, baseline date (Day 0), closed dates (holidays/shutdowns).
- For each row: name, type, study day, window (-before/+after), nights (inpatient only).
- Window "-2/+3" means before=2, after=3. A window of "+/-2" means before=2, after=2.

## Steps (do for each row, in order)

1. target_date = baseline date + study day (days). Baseline date is Day 0.
   Example: baseline 2026-03-02, Day 14 -> 2026-03-16.
2. window_open = target_date minus before days. window_close = target_date plus after days.
3. An OPEN day is Monday to Friday AND not in the closed dates list.
4. If visit_type is inpatient_stay: NEVER move it. scheduled_date = target_date,
   end_date = scheduled_date + nights, status = on_target. (Weekend and closed dates are fine.)
5. Otherwise (clinic_visit or procedure):
   a. If target_date is an open day: scheduled_date = target_date, status on_target.
   b. Else try the NEXT days after the target one at a time (target+1, target+2 ...),
      up to window_close. Take the first open day. status moved_within_window.
   c. If none, try the days BEFORE the target (target-1, target-2 ...), down to window_open.
      Take the first open day found. status moved_within_window.
   d. If no day in the window is open: scheduled_date = target_date, status no_open_day.
   e. end_date = scheduled_date.
6. unplaced_count = how many rows have status no_open_day (0 if none).

## Weekday of a date (no calendar needed)

Weekday of the 1st of each month:
2026: Jan Thu, Feb Sun, Mar Sun, Apr Wed, May Fri, Jun Mon, Jul Wed, Aug Sat, Sep Tue, Oct Thu, Nov Sun, Dec Tue.
2027: Jan Fri, Feb Mon, Mar Mon, Apr Thu, May Sat, Jun Tue, Jul Thu, Aug Sun, Sep Wed, Oct Fri, Nov Mon, Dec Wed.
Weekday of day D = the 1st's weekday moved forward (D-1) days, going around the week.
Example: 2026-03-16: Mar 1 is Sun, 15 days forward = 15 mod 7 = 1 -> Monday.
Month lengths: Jan 31, Feb 28 (2026 and 2027), Mar 31, Apr 30, May 31, Jun 30, Jul 31,
Aug 31, Sep 30, Oct 31, Nov 30, Dec 31. After the last day, go to day 1 of the next month
(Dec 31 -> Jan 1 of the next year).

## Traps (Do Not Do These)

- Do not count the baseline date as Day 1. It is Day 0.
- Do not move an inpatient stay, and do not skip a night: discharge = admission + nights.
- Do not book a clinic visit or procedure on Saturday, Sunday or a closed date.
- Do not leave the window: moved dates must be between window_open and window_close.
- Look forward first, backward only when forward fails.
- Do not change the order of rows. Do not drop rows. Do not add rows.
- Keep "no_open_day" rows in the list with target_date as scheduled_date.
- Write dates with two-digit month and day (2026-04-07, not 2026-4-7).

## Example

Input:
Protocol ABC-12 Schedule of Activities
Subject: S-1042    Baseline (Day 0): 2026-03-02
Clinic closed: 2026-03-16
Activity | Type | Study Day | Window | Nights
Week 2 Visit | clinic visit | 14 | -2/+2 | -
Biopsy Procedure | procedure | 28 | -3/+3 | -
Inpatient PK Stay | inpatient stay | 33 | -1/+1 | 3

Work:
- Week 2 Visit: target 2026-03-16 (Monday) but it is closed. Next day 2026-03-17 is Tuesday, open.
  Window 2026-03-14 to 2026-03-18. moved_within_window.
- Biopsy Procedure: Mar 2 + 28 = 2026-03-30, Monday, open. Window 2026-03-27 to 2026-04-02. on_target.
- Inpatient PK Stay: Mar 2 + 33 = 2026-04-04 (Saturday) is fine for an inpatient stay.
  Discharge = 04-04 + 3 nights = 2026-04-07. Window 2026-04-03 to 2026-04-05.

Output:
{"subject_id": "S-1042", "visits": [{"visit_name": "Week 2 Visit", "visit_type": "clinic_visit", "target_date": "2026-03-16", "window_open": "2026-03-14", "window_close": "2026-03-18", "scheduled_date": "2026-03-17", "end_date": "2026-03-17", "status": "moved_within_window"}, {"visit_name": "Biopsy Procedure", "visit_type": "procedure", "target_date": "2026-03-30", "window_open": "2026-03-27", "window_close": "2026-04-02", "scheduled_date": "2026-03-30", "end_date": "2026-03-30", "status": "on_target"}, {"visit_name": "Inpatient PK Stay", "visit_type": "inpatient_stay", "target_date": "2026-04-04", "window_open": "2026-04-03", "window_close": "2026-04-05", "scheduled_date": "2026-04-04", "end_date": "2026-04-07", "status": "on_target"}], "unplaced_count": 0}

## Second mini example (backward and no slot)

A clinic visit with target Saturday 2026-04-04, window -1/+0: forward has no days (after = 0);
backward Friday 2026-04-03 is open -> scheduled 2026-04-03, moved_within_window.
Same visit with window -0/+0 (Saturday only): no open day -> scheduled 2026-04-04, no_open_day, unplaced_count 1.

## Final check before answering

- Every row present, same order, names copied exactly.
- Every clinic_visit/procedure date is Monday to Friday and not closed.
- end_date equals scheduled_date except for inpatient stays.
- JSON only, valid, no trailing text.
