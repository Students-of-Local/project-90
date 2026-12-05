---
name: s0881
description: Turn a security officer's raw shift log into a JSON shift report that separates daily activities from irregularities (damage, theft, unauthorized persons, unusual occurrences).
---

# Security Shift Report (Project 90, <= 3B Tier)

Input: a raw shift log. It has a header (site, date, officer) and timed notes.
Output: ONE JSON object. No ``` fences. No words before or after it.

## Output Format

{"officer":"...","site":"...","shift_date":"...",
 "entries":[{"time":"...","location":"...","event_type":"...","section":"..."}],
 "activity_count":0,"irregularity_count":0,"incident_report_required":"no"}

Keys must be exactly these, in this order. Entry keys exactly these four.

## Steps

1. Copy officer, site and shift_date from the header character for character.
   Keep capital letters. Do not add labels like "Officer:". Keep the date style as written.
2. Make ONE entry for EVERY timed note, in the same order as the log. Never skip, merge or reorder.
3. For each entry copy time and location exactly as written (keep the capitals, e.g. "Loading Dock 4").
   time is only the clock number ("21:05" or "2105"). location is only the place, not the note.
4. Pick event_type from the table below (one value per entry).
5. Set section from event_type (table below).
6. activity_count = number of entries whose section is daily_activity.
   irregularity_count = number of entries whose section is irregularity.
   The two counts add up to the number of entries.
7. incident_report_required = "yes" if irregularity_count is 1 or more, otherwise "no".

## event_type table (words in the note -> value)

Daily activities (section = "daily_activity"):
- patrol: rounds completed, perimeter walk, patrol completed, all quiet
- visitor_sign_in: visitor signed in, contractor badge issued, delivery logged
- equipment_check: cameras checked, radio tested, alarm panel tested, extinguishers inspected (equipment works, nothing broken)

Irregularities (section = "irregularity"):
- equipment_damage: a tool or device the site runs on is broken or damaged: camera, radio, alarm panel, gate arm, light fixture, badge reader, scanner
- property_damage: the building or its surroundings are broken or damaged: window, door, door frame, fence, wall, graffiti, vehicle scratched
- theft: stolen, theft reported, went missing, taken without permission
- unauthorized_person: trespasser, unauthorized person, no badge, found inside after hours, tailgated in
- unusual_occurrence: suspicious vehicle, unexplained noise, unusual odor, water leak, alarm with no cause found

Note: "unusual_occurrence" counts as an irregularity, not as a daily activity.
Note: a water leak or odd noise with no stated damage is unusual_occurrence, not damage.

If one note has several signals, take the FIRST value in this priority list:
theft, unauthorized_person, equipment_damage, property_damage, unusual_occurrence,
equipment_check, visitor_sign_in, patrol.
(Example: "rounds completed, found window broken" -> property_damage, because damage beats patrol.)

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not write a summary sentence or any key that is not in the skeleton.
- Do not change the case of names: "Harbor Supply Co" stays "Harbor Supply Co".
- Do not put counts in quotes: write 2, not "2".
- Do not drop routine entries. Routine notes are entries too.
- Do not copy the note text into location.
- Do not reorder entries by category. Keep log order.

## Examples

### Example 1
Input:
SHIFT LOG - Harbor Supply Co
Date: 2025-03-14   Officer: Dana Whitfield
21:05 North Lot - rounds completed, all quiet
21:40 Loading Dock 4 - visitor signed in, courier from Ames Freight
22:15 Gate B - gate arm snapped, driver says truck hit it
23:30 Warehouse 2 - trespasser found inside after hours, escorted out

Output:
{"officer":"Dana Whitfield","site":"Harbor Supply Co","shift_date":"2025-03-14","entries":[{"time":"21:05","location":"North Lot","event_type":"patrol","section":"daily_activity"},{"time":"21:40","location":"Loading Dock 4","event_type":"visitor_sign_in","section":"daily_activity"},{"time":"22:15","location":"Gate B","event_type":"equipment_damage","section":"irregularity"},{"time":"23:30","location":"Warehouse 2","event_type":"unauthorized_person","section":"irregularity"}],"activity_count":2,"irregularity_count":2,"incident_report_required":"yes"}

### Example 2 (quiet shift, different date style and time style)
Input:
Pinecrest Medical Plaza night report
officer: Marcus Odell | 14 Mar 2025
2200 Lobby: radio tested, cameras checked, all working
2310 Parking Deck level 2: perimeter walk done
0020 Main Entrance: delivery logged, pharmacy courier

Output:
{"officer":"Marcus Odell","site":"Pinecrest Medical Plaza","shift_date":"14 Mar 2025","entries":[{"time":"2200","location":"Lobby","event_type":"equipment_check","section":"daily_activity"},{"time":"2310","location":"Parking Deck level 2","event_type":"patrol","section":"daily_activity"},{"time":"0020","location":"Main Entrance","event_type":"visitor_sign_in","section":"daily_activity"}],"activity_count":3,"irregularity_count":0,"incident_report_required":"no"}

## Final check before answering

- Number of entries equals number of timed notes in the log.
- activity_count + irregularity_count = number of entries.
- Every section matches its event_type per the table.
- JSON only.
