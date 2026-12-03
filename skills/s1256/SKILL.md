---
name: s1256
description: Report follow-up status for each correspondence item in a tracking log as of a review date.
---

# Correspondence Follow-Up Tracking (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no fences, no prose:

{"office": "<office name>", "review_date": "YYYY-MM-DD", "items": [{"reference": "<ref>", "follow_up_state": "<state>"}]}

`follow_up_state` is exactly one of: overdue, due_within_7_days, on_track, closed.

## Steps

1. Copy the office name exactly as written, with original capitalization, e.g. `Brindle County Clerk Office`.
2. Copy the review date.
3. For each item, in input order, copy the reference exactly.
4. If the item status is closed (words closed, resolved, completed), set follow_up_state to closed.
5. Otherwise compare due date with review date (difference in days = due minus review):
   - difference < 0 -> overdue
   - 0 <= difference <= 7 -> due_within_7_days
   - difference > 7 -> on_track
   Note: due_within_7_days holds when the difference is exactly 7 or less, including on the due date itself.
6. Output every item. Do not drop items.

## Traps

- Do not wrap output in ``` fences.
- Do not change the reference codes or the office name.
- A due date equal to the review date is due_within_7_days, not overdue.

## Example

Input: Office Brindle County Clerk Office, review 2026-03-10. CR-4410 due 2026-03-01 open. CR-4411 due 2026-03-15 closed.
Output: {"office": "Brindle County Clerk Office", "review_date": "2026-03-10", "items": [{"reference": "CR-4410", "follow_up_state": "overdue"}, {"reference": "CR-4411", "follow_up_state": "closed"}]}
