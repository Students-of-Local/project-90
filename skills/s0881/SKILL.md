---
name: s0881
description: Turn a security guard's shift log into a structured shift report of daily activities and irregularities (damage, theft, unauthorized persons, unusual occurrences), as one JSON object.
---

# Security Guard Shift Report (Project 90, <= 3B Tier)

Input: a shift log with a header (site, officer, shift date, shift start) and rows
(time, post, event code, narrative, loss $, action).
Output: ONE JSON object, no ``` fences, no extra words.

## Output Format

{"report_date":"YYYY-MM-DD","site":"...","officer":"...","report_type":"...",
"irregularity_count":0,"total_loss_usd":0,"entries":[
{"logged_at":"YYYY-MM-DDTHH:MM:00Z","location":"...","narrative":"...",
"category":"...","entry_type":"...","priority":"...","action_taken":"...",
"follow_up":"...","loss_usd":0}]}

One entry per log row, in the same order as the log. Never skip, merge or reorder rows.

## Steps

1. Header: `report_date` = the shift date (the day the shift STARTED). Copy `site` and `officer`
   character for character (keep capitals, e.g. `Harbor Supply Co`). Do not add `Officer` or labels.
2. For each row, copy `location` (the post) and `narrative` (the note) exactly as written.
3. `logged_at`: shift date + row time + `:00Z`. If the row time is EARLIER than the shift start
   time, the row is after midnight: use the NEXT calendar day.
   - Shift 18:00 on 2025-03-14: 21:45 -> 2025-03-14T21:45:00Z; 00:20 -> 2025-03-15T00:20:00Z.
   - Time equal to or later than the start stays on the shift date.
   - Month/year end: 2025-03-31 -> next day 2025-04-01; 2025-12-31 -> 2026-01-01.
   - Day shift (start 06:00, rows 06:15, 13:40): no row is earlier than start, all same day.
4. `category`: pick by the event code or phrase in the row (exactly one of eight):
   - patrol_round: PATROL, rounds completed, perimeter walk
   - visitor_log: VISITOR, sign-in, delivery received
   - system_check: CHECK, alarm test, doors locked and secured
   - equipment_damage: EQUIP DMG, equipment damaged, device broken
   - property_damage: PROP DMG, property damaged, vandalism
   - theft: THEFT, stolen, items missing
   - unauthorized_person: TRESPASS, unauthorized person, no badge
   - unusual_occurrence: UNUSUAL, unexplained, strange noise
5. `entry_type`: `daily_activity` for patrol_round, visitor_log, system_check.
   `irregularity` for the other five categories.
6. `loss_usd`: the Loss column as a plain number. Remove `$` and commas, keep every digit:
   `1,250.50` -> 1250.5, `$12,000` -> 12000, none -> 0.
7. `action_taken`: one of `none`, `supervisor_notified`, `police_called`, `facilities_called`
   (no action / n/a -> none; PD called -> police_called; maintenance called -> facilities_called).
8. `priority`:
   - daily_activity -> `routine`
   - irregularity that is theft or unauthorized_person -> `urgent`
   - any other irregularity with loss_usd 1000 or more -> `urgent`
   - any other irregularity (loss under 1000) -> `review`
   (Here `urgent` is a rule, not a feeling: a 999 equipment_damage is `review`.)
9. `follow_up`:
   - daily_activity -> `none` (even if an action is logged)
   - irregularity with police_called -> `police_report_copy`
   - irregularity with facilities_called -> `work_order_copy`
   - irregularity with supervisor_notified or none -> `supervisor_review`
10. `irregularity_count` = number of entries with entry_type irregularity (a whole number).
11. `total_loss_usd` = sum of all loss_usd values, 2 decimals at most (240.5 + 1800 = 2040.5).
12. `report_type` = `activity_with_incidents` if irregularity_count is 1 or more, else `activity_only`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not rewrite or shorten narratives or locations; copy them.
- Do not drop routine rows; daily activities are part of the report.
- Do not use the row's own date; a row after midnight belongs to the next day.
- Do not put numbers in quotes. Do not add fields.

## Example

Input:
Site: Harbor Supply Co   Officer: Dana Whitfield   Date: 2025-03-14   Shift start: 18:00
Time | Post | Code | Narrative | Loss | Action
18:10 | Main Gate | PATROL | Opening round of lot A completed, all gates locked | $0 | none
21:45 | Dock 4 | THEFT | Two pallet jacks reported missing from cage | $1,800 | police called
00:20 | Lobby | TRESPASS | Man without badge found in stairwell, escorted out | $0 | supervisor notified
02:05 | Server Room | EQUIP DMG | Door card reader cracked | $240.50 | facilities called

Output:
{"report_date":"2025-03-14","site":"Harbor Supply Co","officer":"Dana Whitfield","report_type":"activity_with_incidents","irregularity_count":3,"total_loss_usd":2040.5,"entries":[
{"logged_at":"2025-03-14T18:10:00Z","location":"Main Gate","narrative":"Opening round of lot A completed, all gates locked","category":"patrol_round","entry_type":"daily_activity","priority":"routine","action_taken":"none","follow_up":"none","loss_usd":0},
{"logged_at":"2025-03-14T21:45:00Z","location":"Dock 4","narrative":"Two pallet jacks reported missing from cage","category":"theft","entry_type":"irregularity","priority":"urgent","action_taken":"police_called","follow_up":"police_report_copy","loss_usd":1800},
{"logged_at":"2025-03-15T00:20:00Z","location":"Lobby","narrative":"Man without badge found in stairwell, escorted out","category":"unauthorized_person","entry_type":"irregularity","priority":"urgent","action_taken":"supervisor_notified","follow_up":"supervisor_review","loss_usd":0},
{"logged_at":"2025-03-15T02:05:00Z","location":"Server Room","narrative":"Door card reader cracked","category":"equipment_damage","entry_type":"irregularity","priority":"review","action_taken":"facilities_called","follow_up":"work_order_copy","loss_usd":240.5}]}

Note: the 00:20 and 02:05 rows are earlier than 18:00, so they are on 2025-03-15.
