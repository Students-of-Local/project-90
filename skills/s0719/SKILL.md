---
name: s0719
description: Read an AV equipment fault log, decide which repairs are major, and output the supervisor notice (who, how urgent, why) for every row as JSON.
---

# Notify Supervisors of Major Equipment Repairs (Project 90, <= 3B Tier)

Input: a fault log from an audio/video facility. It has a heading with the facility name, a rule that defines a major repair with a dollar amount, and one row per piece of equipment. The output is ONE JSON object. No ``` fences, no extra words.

## Output Format

{"facility":"<name>","major_count":<int>,"notices":[{"equipment":"<name>","supervisor":"<name>","estimated_cost":<int>,"repair_class":"major|minor|none","reason":"vendor_service|replace_unit|over_threshold|not_major","notice":"call_now|email_today|log_only"}]}

One entry in `notices` for EVERY row, in the same order as the log. Never skip or reorder rows.

## Steps

1. Copy the facility name character for character (capitals and spaces). Leave out dates and words like "Fault Log".
2. Find the dollar amount in the major-repair rule. Call it THRESHOLD. Remove commas: `1,500` becomes `1500`; `12,000` becomes `12000`.
3. For each row copy: equipment name (no asset tag, no ticket number), supervisor full name (no title, no "Supervisor:"), and the estimate as a whole number without $ or commas (`$4,200` becomes `4200`; no repair means `0`).
4. Read the repair planned in the row and map it to one repair type:
   - "no repair needed", "no action" = none
   - "clean and adjust", "recalibrate" = cleaning_adjustment
   - "swap part in house", "replace card or cable in house" = part_swap
   - "send to vendor", "vendor repair" = vendor_service
   - "replace unit", "replace whole unit" = replace_unit
5. Fill `reason` and `repair_class`. Use the FIRST line that fits:
   - repair type none -> reason not_major, class none
   - repair type vendor_service -> reason vendor_service, class major
   - repair type replace_unit -> reason replace_unit, class major
   - estimate >= THRESHOLD (equal counts!) -> reason over_threshold, class major
   - otherwise (cleaning_adjustment or part_swap under THRESHOLD) -> reason not_major, class minor
6. Fill `notice`:
   - class minor or none -> log_only
   - class major AND (condition is "out of service" / "not powering up" OR next booking is 3 days or fewer away, 0 counts) -> call_now
   - any other major -> email_today
   A row that is "intermittent" or "in service" and booked in 4 or more days is NOT urgent.
7. `major_count` = number of entries whose repair_class is major.
8. Check: same number of notices as log rows; every supervisor spelled as in the log; all numbers are plain integers (no quotes).

## Meaning of the labels (differs from everyday use)

- "major" means ONLY: vendor repair, whole-unit replacement, or estimate at or above THRESHOLD. A broken item with a cheap in-house fix is "minor", even if it is out of service.
- A cost only counts when a repair is planned. Repair type none is always class none.
- "over_threshold" is used only when the repair type is part_swap or cleaning_adjustment and the estimate is at or above THRESHOLD.
- "log_only" means the supervisor is not notified; it is only written in the log.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not drop rows that need no notice; they stay with log_only.
- Do not write 4,200 or "4200" for the cost; write 4200 with no quotes.
- Do not use the days column or condition to decide major; they only decide call_now vs email_today.
- Ignore ticket numbers, asset tags, dates and technician notes; they are not facts to output.
- The rows may be a table or sentences. Still output every row once.

## Example

Input:
Harbor Point Broadcast Center - Equipment Fault Log, 14 May
Policy: a repair is MAJOR if it is sent to a vendor, needs a replacement unit, or is estimated at $1,500 or more.
Row 1 | Studio B Vision Mixer (AT-2231) | Supervisor: Marisol Vance | out of service | send to vendor | est $4,200 | next booked in 2 days
Row 2 | Edit Suite 3 Monitor | Supervisor: Ken Oduya | in service | clean and adjust | est $90 | next booked in 6 days
Row 3 | Camera 4 Tripod Head | Supervisor: Dana Whitlock | intermittent | swap part in house | est $1,800 | next booked in 9 days
Row 4 | Truck Rack Fan | Supervisor: Dana Whitlock | in service | no repair needed | est $0 | next booked in 12 days

Work: THRESHOLD = 1500. Row 1 vendor -> major, out of service -> call_now. Row 2 minor. Row 3 part swap but 1800 >= 1500 -> over_threshold, intermittent and 9 days -> email_today. Row 4 none.

Output:
{"facility":"Harbor Point Broadcast Center","major_count":2,"notices":[{"equipment":"Studio B Vision Mixer","supervisor":"Marisol Vance","estimated_cost":4200,"repair_class":"major","reason":"vendor_service","notice":"call_now"},{"equipment":"Edit Suite 3 Monitor","supervisor":"Ken Oduya","estimated_cost":90,"repair_class":"minor","reason":"not_major","notice":"log_only"},{"equipment":"Camera 4 Tripod Head","supervisor":"Dana Whitlock","estimated_cost":1800,"repair_class":"major","reason":"over_threshold","notice":"email_today"},{"equipment":"Truck Rack Fan","supervisor":"Dana Whitlock","estimated_cost":0,"repair_class":"none","reason":"not_major","notice":"log_only"}]}
