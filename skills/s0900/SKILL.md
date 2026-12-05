---
name: s0900
description: Update a casino surveillance log from a shift notebook - date each new observation, classify it, skip duplicates, number the new entries, and give the shift close action as JSON.
---

# Surveillance Log Update (Project 90, <= 3B Tier)

You get a shift notebook: a header (property, shift date, shift start), an excerpt of the EXISTING log, and NEW raw notes. You develop the new log entries and maintain the log (no duplicates, correct numbering, chronological order).

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"property":"<name>","shift_start_at":"YYYY-MM-DDTHH:MM:00Z","entries":[{"location":"<text>","logged_at":"YYYY-MM-DDTHH:MM:00Z","category":"<enum>","priority":"<enum>","action":"<enum>","entry_no":0}],"next_entry_no":0,"added_count":0,"high_priority_added":0,"shift_close":"<enum>"}

`entries` has ONE item per NEW note, in the SAME order the notes are written (do not sort it).

## Steps

1. Copy the property name character for character (for example `Harbor Lights Casino`). Copy each location character for character (`Table BJ-04`, `Cage window 2`).
2. shift_start_at = shift date + `T` + shift start + `:00Z`.
3. For each new note choose `category` from the words in the note:
   - cheating_suspected: past posting, marking cards, chip palming, collusion
   - procedure_violation: fill slip not signed, skipped card count, unattended bank, unauthorized access
   - patron_dispute: argument over payout, verbal altercation, dispute
   - medical_safety: patron fell, medical assistance, spill hazard
   - routine_activity: routine, no irregularities, normal play
4. `logged_at`: the note time on the shift date. If the note time is EARLIER than the shift start time, the note is after midnight: use the NEXT calendar day (end of month rolls over: 2026-03-31 becomes 2026-04-01). Time equal to or later than shift start stays on the shift date. Seconds are always `00`.
5. `priority` (check in this order):
   - high: category is cheating_suspected, OR dollar exposure is 5000 or more
   - medium: category is procedure_violation, patron_dispute or medical_safety, OR exposure is 1000 or more
   - low: everything else
   Exposure: remove `$` and commas (`$1,200` is 1200, `$12,000` is 12000).
6. `action`: skip_duplicate ONLY if an EXISTING log entry has the same time AND the same location AND the same category. Otherwise add_to_log. (A different time or different location is NOT a duplicate.)
7. `entry_no`: skip_duplicate gets 0. For add_to_log: the first new number = (highest existing entry number) + 1. Put the add_to_log notes in time order by logged_at (earliest first; same time: the one written first) and give them consecutive numbers starting at that first new number. The notes jotted out of order get numbers by TIME, not by the order written.
8. `added_count` = number of add_to_log. `next_entry_no` = first new number + added_count. `high_priority_added` = number of add_to_log entries whose priority is high (skipped ones do not count).
9. `shift_close`: notify_supervisor if high_priority_added is 1 or more, otherwise routine_close.

## Traps (Do Not Do These)

- Do not reorder `entries`; only the numbers follow time order.
- Do not mark a note duplicate because only the location matches.
- A time like 00:20 on a 22:00 shift is the NEXT day.
- Do not put the dollar sign, comma or text in numbers. All counts are plain integers.
- Do not invent locations or categories; use only the enum words above.

## Example

Input:
Harbor Lights Casino - Surveillance Shift Notebook
Shift date 2026-03-14, shift start 22:00
EXISTING LOG
#12 | 22:40 | Table BJ-04 | routine, no irregularities
#13 | 23:15 | Cage window 2 | fill slip not signed
NEW NOTES
- 00:20 Table BJ-04: dealer chip palming, exposure approx $1,200
- 23:15 Cage window 2: fill slip not signed, exposure $0
- 23:50 Slot bank C: patron fell near stool, exposure $0

Reasoning:
- Note 1: cheating_suspected, high. 00:20 is before 22:00, so 2026-03-15T00:20:00Z. Not in log: add.
- Note 2: procedure_violation, medium. 2026-03-14T23:15:00Z. #13 has same time, location, category: skip, entry_no 0.
- Note 3: medical_safety, medium. 2026-03-14T23:50:00Z. add.
- Highest existing is 13, so first new number is 14. Time order: note 3 (23:50) gets 14, note 1 (00:20) gets 15. next_entry_no 16.

Output:
{"property":"Harbor Lights Casino","shift_start_at":"2026-03-14T22:00:00Z","entries":[{"location":"Table BJ-04","logged_at":"2026-03-15T00:20:00Z","category":"cheating_suspected","priority":"high","action":"add_to_log","entry_no":15},{"location":"Cage window 2","logged_at":"2026-03-14T23:15:00Z","category":"procedure_violation","priority":"medium","action":"skip_duplicate","entry_no":0},{"location":"Slot bank C","logged_at":"2026-03-14T23:50:00Z","category":"medical_safety","priority":"medium","action":"add_to_log","entry_no":14}],"next_entry_no":16,"added_count":2,"high_priority_added":1,"shift_close":"notify_supervisor"}
