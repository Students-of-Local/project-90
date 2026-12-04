---
name: s0297
description: Read a web operations log and, for every line, decide which user notice to send (problem, resolution, or change), to whom, by which channel, and how many days ahead. Output one JSON object.
---

# Web Site User Notices (Project 90, <= 3B Tier)

You are a web administrator. Every log line is one event. You decide the notice for each line.
The log may be a table with | bars, a bullet list, or sentences. Ignore columns you do not need
(owner, priority, clock times, comments).

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences, no explanation.

  {"site": "<site name>", "notices": [
    {"ticket_id": "...", "system": "...", "notice_type": "...", "audience": "...", "channel": "...", "lead_days": 0}
  ]}

One item in "notices" per log line, in the same order as the log. Never skip or merge lines.

## Steps (do them for each line, in order)

1. Copy the site name from the log header, character for character (example: Harbor Supply Co).
2. Copy ticket_id exactly (example: WEB-310). Copy system exactly, with its capitalization (example: Order Tracker).
3. Find the EVENT word on the line (ignore upper or lower case) and look it up in Table A.
4. Find the AUDIENCE words on the line and look them up in Table B.
5. Find the minutes number on the line. Remove commas (1,440 becomes 1440). Only used for "resolved" lines.
6. Choose the channel with the channel rules below.
7. Write the item.

## Table A: event word -> notice_type, base channel, lead_days

  event words on the line                | notice_type | base channel     | lead_days
  "outage" or "is down"                  | problem     | banner_and_email | 0
  "slow" or "degraded"                   | problem     | banner           | 0
  "resolved" or "fixed"                  | resolution  | see rule 2       | 0
  "release" or "new version"             | change      | banner           | 3
  "maintenance window" or "scheduled downtime" | change | banner_and_email | 7

The notice_type words are ONLY problem, resolution, change. Never write outage, fixed, release, etc.

## Table B: audience words -> audience value (use underscores exactly)

  "all visitors" or "public site"        -> all_visitors
  "account holders" or "logged-in users" -> account_holders
  "staff only" or "internal users"       -> staff

## Channel rules (apply in this order, first match wins)

1. If audience is staff: channel = email. (Staff get no public banner.) lead_days still comes from Table A.
2. If the event is resolved/fixed: channel = banner_and_email when minutes is 60 or MORE (60 counts);
   channel = banner when minutes is 59 or less.
3. Otherwise use the base channel from Table A.

Values: banner = site banner only. email = email only. banner_and_email = both.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add text before or after the JSON.
- lead_days is a number (0, 3 or 7), not a string. Only release = 3 and maintenance = 7; everything else 0.
- Minutes matter ONLY for resolved/fixed lines. A 1440-minute maintenance is still lead_days 7, banner_and_email.
- Rule 1 (staff) beats rule 2. A fixed line for staff with 200 minutes is channel email.
- Do not change names: keep Order Tracker, not order tracker. Keep ids like WEB-310 unchanged.
- Do not drop lines that look unimportant. Do not add lines that are not in the log.
- Audience values are all_visitors, account_holders, staff. Not "all visitors", not "customers".

## Example

Input:

  Harbor Supply Co - Web Operations Log
  Ticket  | System           | Event                        | Who                     | Minutes | Owner
  WEB-310 | Order Tracker    | outage, site is down         | public site             | 95      | Dana
  WEB-311 | Gift Card Lookup | slow responses               | account holders         | 40      | Eli
  WEB-298 | Checkout         | RESOLVED                     | all visitors            | 130     | Dana
  WEB-315 | Admin Console    | maintenance window           | staff only              | 45      | Priya
  WEB-316 | Wishlist         | release 4.2                  | logged-in users         | 10      | Eli

Output:

  {"site": "Harbor Supply Co", "notices": [
  {"ticket_id": "WEB-310", "system": "Order Tracker", "notice_type": "problem", "audience": "all_visitors", "channel": "banner_and_email", "lead_days": 0},
  {"ticket_id": "WEB-311", "system": "Gift Card Lookup", "notice_type": "problem", "audience": "account_holders", "channel": "banner", "lead_days": 0},
  {"ticket_id": "WEB-298", "system": "Checkout", "notice_type": "resolution", "audience": "all_visitors", "channel": "banner_and_email", "lead_days": 0},
  {"ticket_id": "WEB-315", "system": "Admin Console", "notice_type": "change", "audience": "staff", "channel": "email", "lead_days": 7},
  {"ticket_id": "WEB-316", "system": "Wishlist", "notice_type": "change", "audience": "account_holders", "channel": "banner", "lead_days": 3}
  ]}

Why: WEB-298 is resolved with 130 minutes (60 or more), so banner_and_email. WEB-315 is staff, so email by rule 1.

## Example 2 (sentence layout)

Input:

  Quillon Library Network: INC-5521 Catalog Search was fixed after 35 minutes for account holders.
  INC-5524 Room Booking has scheduled downtime of 1,440 minutes for all visitors.

Output:

  {"site": "Quillon Library Network", "notices": [
  {"ticket_id": "INC-5521", "system": "Catalog Search", "notice_type": "resolution", "audience": "account_holders", "channel": "banner", "lead_days": 0},
  {"ticket_id": "INC-5524", "system": "Room Booking", "notice_type": "change", "audience": "all_visitors", "channel": "banner_and_email", "lead_days": 7}
  ]}

## Final check before answering

- Same number of items as log lines, same order.
- Every channel and lead_days follows the tables and rules above.
- Output starts with { and ends with }.
