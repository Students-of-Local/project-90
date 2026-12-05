---
name: s1256
description: Build a correspondence follow-up tracking summary from a log of items with receipt dates, owners, status and a follow-up window.
---

# Correspondence Follow-Up Tracking (Project 90, <= 3B Tier)

## Task

The input is a correspondence log with an office name, an as-of date, a follow-up window in days, and a list of items. For each item compute:

1. `follow_up_due` = `received_date` + `follow_up_window_days` calendar days. Format YYYY-MM-DD.
2. `days_outstanding` = number of calendar days from `received_date` to `as_of_date`.
3. `status` = the item's status, copied as one of: `awaiting_reply`, `reply_sent`, `escalated`.
4. `overdue` = `yes` if the item is not closed AND `as_of_date` is strictly after `follow_up_due`; otherwise `no`. An item that is closed is never overdue.

Then count `overdue_count` = number of items with `overdue` = `yes`.

## Output Format

Return ONLY a JSON object, no markdown fences, no prose:

{"office": "...", "as_of_date": "YYYY-MM-DD", "items": [{"ref": "...", "owner": "...", "follow_up_due": "YYYY-MM-DD", "days_outstanding": 0, "status": "...", "overdue": "yes"}], "overdue_count": 0}

Keep the items in the same order as the input log.

## Steps

1. Read the office name, as-of date, and window days from the header.
2. For each item, copy `ref` and `owner` exactly, including capitalization.
3. Add the window days to the received date to get `follow_up_due`. Count days carefully across month ends.
4. Count days from received date to as-of date for `days_outstanding`.
5. Set `overdue` using the rule above. Remember: closed items are never overdue, and the due date itself is not overdue (strictly after).
6. Count the overdue items into `overdue_count`.

## Traps

- Do not wrap output in fences.
- Do not round or change `ref` values; keep the prefix and digits.
- An item due exactly on the as-of date is NOT overdue.
- Do not drop items, even if they look like duplicates; output every item in input order.

## Example

Input: office `Riverside Municipal Clerk`, as-of 2026-03-20, window 14, item CR-0412 received 2026-03-01, owner `Ortega Records Unit`, status awaiting reply, closed no.

Output item: {"ref": "CR-0412", "owner": "Ortega Records Unit", "follow_up_due": "2026-03-15", "days_outstanding": 19, "status": "awaiting_reply", "overdue": "yes"}
