---
name: s0055
description: Book a study subject's clinic visits, procedures and inpatient stays inside protocol windows, avoiding closures and unavailable dates, and answer with one JSON object.
---

# Schedule Subject Visits (Project 90, <= 3B Tier)

Input: a protocol schedule of assessments, the subject's baseline date, site closed dates, subject unavailable dates. Output: ONE JSON object. No ``` fences, no other words.

## Output Format

{"subject_id":"S-1043","visits":[{"visit_name":"Week 2 Clinic Visit","scheduled_date":"2026-03-17","end_date":"2026-03-17","status":"scheduled"}]}

- One entry in "visits" per schedule row, in the same order as the input.
- Copy subject_id and visit_name character for character (keep capital letters, hyphens, spaces).
- Dates are always YYYY-MM-DD.
- status is only "scheduled" or "needs_review".

## Steps (do them in order for EVERY visit row)

1. Read the baseline date (Day 0). Read the site closed dates and the subject unavailable dates.
2. For the row, read: visit type, Day number, window, nights.
   - Type: "Outpatient" / "Clinic visit" = clinic visit. "Procedure" = procedure. "Inpatient" / "Overnight admission" = inpatient stay.
   - Window "-2/+3" means 2 days earlier allowed, 3 days later allowed. "+/-2" means 2 and 2. "0" or none means 0 and 0.
3. TARGET date = baseline date + Day number days. Count carefully across month ends (Jan 31, Feb 28 (29 in leap year), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31).
4. List candidate dates in THIS order: target, target-1, target+1, target-2, target+2, ... Stop at the window limits (skip a side once its limit is used up). Example window -2/+3: target, -1, +1, -2, +2, +3.
5. A candidate is BLOCKED when:
   - it is in the subject unavailable list (every visit type), or
   - the visit is a clinic visit or procedure AND (it is a Saturday or Sunday OR it is in the site closed list).
   An inpatient admission is NOT blocked by weekends or site closures. Only unavailable dates block it.
6. Take the FIRST candidate that is not blocked. That is scheduled_date and status is "scheduled".
7. If every candidate is blocked: scheduled_date = the TARGET date and status = "needs_review".
8. end_date = scheduled_date + nights. Nights is 0 for clinic visits and procedures (end_date = scheduled_date). For an inpatient stay add the stated nights (admit 2026-03-08, 3 nights -> 2026-03-11).

## Weekday help

The weekday repeats every 7 days. If the baseline is a Monday, then day 7, 14, 21, 28 are Mondays; day 5 and 6 are Saturday and Sunday; day 12 and 13 are Saturday and Sunday. Use: weekday of target = baseline weekday + (days mod 7). If the input gives the baseline weekday, use it; otherwise work it out from the calendar.

## Traps (Do Not Do These)

- Do not try later dates before earlier ones: order is target, -1, +1, -2, +2.
- Do not block inpatient admissions on weekends or site closures.
- Do not forget that unavailable dates block ALL types.
- Do not move a date outside its window. If nothing fits, use needs_review with the target date.
- Do not change the order of visits or rename them.
- Do not add keys such as notes or type.

## Example

Input:
```
STUDY RX-204 - SCHEDULE OF ASSESSMENTS (excerpt)
Subject: S-1043    Baseline (Day 0): 2026-03-02 (Monday)
Site closed: 2026-03-16, 2026-03-30
Subject cannot attend: 2026-03-09
Visit                  | Type       | Day | Window | Nights
Week 2 Clinic Visit    | Outpatient | 14  | -2/+2  | 0
Biopsy Procedure       | Procedure  | 21  | -0/+3  | 0
Inpatient Dosing Stay  | Inpatient  | 7   | -1/+1  | 3
Day 28 Visit           | Outpatient | 28  | 0      | 0
```

Work:
- Week 2 Clinic Visit: target 03-16 (closed). -1 = 03-15 Sunday blocked. +1 = 03-17 Tuesday open -> 2026-03-17, end same, scheduled.
- Biopsy Procedure: target 03-23 Monday open -> 2026-03-23, scheduled.
- Inpatient Dosing Stay: target 03-09 (subject unavailable). -1 = 03-08 Sunday, inpatient so allowed -> admit 2026-03-08, end 2026-03-11, scheduled.
- Day 28 Visit: target 03-30 closed, window 0 -> needs_review, 2026-03-30, end 2026-03-30.

Output:
{"subject_id":"S-1043","visits":[{"visit_name":"Week 2 Clinic Visit","scheduled_date":"2026-03-17","end_date":"2026-03-17","status":"scheduled"},{"visit_name":"Biopsy Procedure","scheduled_date":"2026-03-23","end_date":"2026-03-23","status":"scheduled"},{"visit_name":"Inpatient Dosing Stay","scheduled_date":"2026-03-08","end_date":"2026-03-11","status":"scheduled"},{"visit_name":"Day 28 Visit","scheduled_date":"2026-03-30","end_date":"2026-03-30","status":"needs_review"}]}
