---
name: s0218
description: Read a project milestone and deliverable tracker with a report date and output each item's monitoring status, days late, counts and an overall rating as one JSON object.
---

# Monitor Milestones and Deliverables (Project 90, <= 3B Tier)

The input is a project tracker (table, bullet list, or lines like `Due: ...`) with a report date.
You output ONE JSON object. No ``` fences. No words before or after it.

## Output Format

{"project":"<project name>","items":[{"name":"<item name>","item_type":"milestone","status":"upcoming","days_late":0}],"overdue_count":0,"at_risk_count":0,"overall":"green"}

- Keys, exactly: project, items, overdue_count, at_risk_count, overall.
- Each item has exactly: name, item_type, status, days_late.
- Put one item object per tracker row, in the SAME ORDER as the tracker. Never skip or reorder a row.
- project and every name: copy character for character, same capitalization (for example `Harbor Supply Co Portal Upgrade`, `Test Plan`). Leave out ID codes (like M3 or D-12), owners, dates.
- item_type is `milestone` or `deliverable` (lower case), as the row is labelled.
- days_late is a whole number, never a string.

## Step 1: Collect the facts

1. Find the report date (labelled Report date, Status date, As of, Today). Call it REPORT.
2. For each row find: type, name, DUE (the Due column date), FINISHED (the Finished / Actual / Completed date; blank, `-` or `not yet` means NOT finished), PERCENT (percent complete, `60%` means 60).
3. Ignore start dates, owners, notes, budgets and any other columns.

## Step 2: Day numbers (only needed when you must subtract dates)

Dates are YYYY-MM-DD in 2026 or 2027 (neither is a leap year).
Day number = (year - 2026) * 365 + (days before the month) + day.
Days before the month: Jan 0, Feb 31, Mar 59, Apr 90, May 120, Jun 151, Jul 181, Aug 212, Sep 243, Oct 273, Nov 304, Dec 334.
Example: 2026-03-10 = 59 + 10 = 69. 2027-01-03 = 365 + 0 + 3 = 368.
To compare which date is earlier: compare year, then month, then day.

## Step 3: Status of each item (use the FIRST rule that fits)

A. FINISHED has a date:
   - FINISHED is the same day as DUE or earlier -> status `done_on_time`, days_late 0.
   - FINISHED is later than DUE -> status `done_late`, days_late = daynumber(FINISHED) - daynumber(DUE).
B. FINISHED is empty (item still open) and DUE is earlier than REPORT -> status `overdue`, days_late = daynumber(REPORT) - daynumber(DUE).
C. Open, DUE is REPORT or later. Let LEFT = daynumber(DUE) - daynumber(REPORT). days_late is 0.
   - LEFT more than 7 -> `upcoming`.
   - LEFT 0 to 7 and PERCENT below 50 -> `at_risk`.
   - LEFT 0 to 7 and PERCENT 50 or more -> `due_soon`.

Watch out: `due_soon` and `at_risk` are for OPEN items only. A finished item is never overdue, even if it was late: it is `done_late`.
Watch out: `overdue` means open and past due. Open and due exactly on REPORT is NOT overdue (LEFT = 0).
Watch out: 100 percent but no finished date still counts as open; follow rules B and C.

## Step 4: Counts and overall

- overdue_count = how many items have status `overdue`.
- at_risk_count = how many items have status `at_risk`.
- overall: `red` if overdue_count is 2 or more; else `amber` if overdue_count is 1 or at_risk_count is 1 or more; else `green`.
- `done_late` items do not count toward either number.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not change names (no trimming words, no re-casing, no adding the type).
- Do not mix up the Due date and the Finished date columns.
- Do not use the percent for finished items or for overdue items.
- Do not forget the year when a due date is in 2027: add 365.
- Do not write numbers as text (`"7"`); write 7.

## Example 1 (table)

Input:
  Harbor Supply Co Portal Upgrade - Milestone & Deliverable Tracker
  Report date: 2026-03-10
  Type | Item | Owner | Due | Finished | % Done
  Milestone | Kickoff complete | R. Vale | 2026-01-15 | 2026-01-15 | 100%
  Deliverable | Requirements Document | T. Okoro | 2026-02-20 | 2026-02-27 | 100%
  Milestone | Vendor contract signed | R. Vale | 2026-02-27 | - | 60%
  Deliverable | Test Plan | M. Lind | 2026-03-14 | - | 30%
  Milestone | Design review | T. Okoro | 2026-03-16 | - | 80%
  Deliverable | User Training Guide | M. Lind | 2026-04-30 | - | 10%

Work:
- Kickoff: finished = due -> done_on_time, 0.
- Requirements Document: 2026-02-27 is day 31+27=58, due is 31+20=51 -> done_late, 7.
- Vendor contract: open, due 2026-02-27 (58) is before report (69) -> overdue, 69-58 = 11.
- Test Plan: due 59+14=73, LEFT = 73-69 = 4, percent 30 < 50 -> at_risk.
- Design review: due 59+16=75, LEFT = 6, percent 80 -> due_soon.
- User Training Guide: due 90+30=120, LEFT = 51 -> upcoming.
- overdue_count 1, at_risk_count 1 -> amber.

Output:
{"project":"Harbor Supply Co Portal Upgrade","items":[{"name":"Kickoff complete","item_type":"milestone","status":"done_on_time","days_late":0},{"name":"Requirements Document","item_type":"deliverable","status":"done_late","days_late":7},{"name":"Vendor contract signed","item_type":"milestone","status":"overdue","days_late":11},{"name":"Test Plan","item_type":"deliverable","status":"at_risk","days_late":0},{"name":"Design review","item_type":"milestone","status":"due_soon","days_late":0},{"name":"User Training Guide","item_type":"deliverable","status":"upcoming","days_late":0}],"overdue_count":1,"at_risk_count":1,"overall":"amber"}

## Example 2 (list layout, year change)

Input:
  Northgate Clinic Intake System
  Status date: 2026-12-28
  - Deliverable: Beta Release Notes. Due 2026-12-15. Finished 2026-12-15. 100% complete.
  - Milestone: Security audit passed. Due 2026-12-20. Not finished. 40% complete.
  - Milestone: Go-live readiness. Due 2027-01-03. Not finished. 70% complete.
  - Deliverable: Operations Runbook. Due 2027-02-12. Not finished. 5% complete.

Work: REPORT = 334+28 = 362. Security audit: due 334+20 = 354, before report -> overdue, 362-354 = 8.
Go-live: due 365+3 = 368, LEFT = 6, percent 70 -> due_soon.
Runbook: due 365+31+12 = 408, LEFT = 46 -> upcoming.

Output:
{"project":"Northgate Clinic Intake System","items":[{"name":"Beta Release Notes","item_type":"deliverable","status":"done_on_time","days_late":0},{"name":"Security audit passed","item_type":"milestone","status":"overdue","days_late":8},{"name":"Go-live readiness","item_type":"milestone","status":"due_soon","days_late":0},{"name":"Operations Runbook","item_type":"deliverable","status":"upcoming","days_late":0}],"overdue_count":1,"at_risk_count":0,"overall":"amber"}

## Last check before answering

- Same number of items as tracker rows, same order.
- Each status follows rule A, B or C; days_late is 0 unless status is done_late or overdue.
- Counts match the statuses you wrote; overall follows Step 4.
- Valid JSON, nothing outside the braces.
