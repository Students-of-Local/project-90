---
name: s0881
description: Turn a raw security guard shift log into a JSON shift report that separates daily activities from irregularities (damage, theft, unauthorized persons, unusual occurrences).
---

# Security Shift Report (Project 90, <= 3B Tier)

Input: a shift log with a header (site, officer, date) and timed entries (time, location, note, estimated loss, action taken).
Output: ONE JSON object. No markdown fences, no extra words before or after.

## Output Format

{"site":"<site>","guard":"<officer>","shift_date":"YYYY-MM-DD","report_due":"YYYY-MM-DD",
"entries":[{"time":"HH:MM","location":"<place>","category":"<category>","section":"<section>","severity":"<severity>"}],
"irregularity_count":0,"total_loss":0.0,"highest_severity":"none","overall_status":"all_routine"}

One object in "entries" per log entry, same order as the log. Never skip, merge or reorder.

## Steps

1. Copy site and officer name character for character, keeping capitals (`Harbor Supply Co`, `Dana Whitfield`). No labels like "Site:".
2. Write shift_date as YYYY-MM-DD.
3. For each entry copy time and location exactly as written (`22:40`, `Dock 3`).
4. Pick category from the note (table below).
5. section: category is routine_patrol or access_control -> "daily_activity". Any other category -> "incident_report".
6. severity (use the entry's loss value and action taken):
   - daily_activity -> "none".
   - "critical" if loss >= 5000, OR (category is theft or unauthorized_person AND action is police called).
   - else "major" if loss >= 500, OR action is police called, OR category is theft or unauthorized_person.
   - else "minor".
   (Loss: remove $ and commas, keep every digit: 6,200.00 is 6200.00, 12,000 is 12000.)
7. irregularity_count = number of entries whose section is "incident_report".
8. total_loss = sum of the loss of ALL entries, keep cents (350 + 6200 = 6550.0).
9. highest_severity = the highest of the entry severities: none < minor < major < critical.
10. overall_status: irregularity_count 0 -> "all_routine"; highest_severity "critical" -> "escalate"; otherwise "irregularities_logged".
11. report_due: if irregularity_count is 0, same as shift_date. Otherwise shift_date plus ONE day (2026-03-31 -> 2026-04-01; 2026-02-28 -> 2026-03-01 in a non-leap year; 2026-12-31 -> 2027-01-01).

## Category table (pick exactly one)

- routine_patrol: patrol or rounds completed, all secure, doors checked and locked.
- access_control: visitor, driver or contractor signed in/out, delivery received, badge issued, vehicle logged.
- equipment_damage: company equipment broken or faulty: camera, alarm panel, radio, forklift, gate motor.
- property_damage: building or site damaged: window broken, fence cut, door forced, graffiti, vehicle dented.
- theft: stolen, theft, missing from, burglary.
- unauthorized_person: unauthorized person, trespasser, no badge, unescorted visitor, found in restricted area.
- unusual_occurrence: odd event that fits none above: strange noise, unexplained alarm, suspicious package, water leak, smell of smoke.
If one note fits two, take the one higher in this order: theft, unauthorized_person, property_damage, equipment_damage, unusual_occurrence, access_control, routine_patrol.
"Action taken" is only used for severity. Its police-called wording is "police called" or "police notified".

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not drop routine entries: they stay in "entries" with section "daily_activity" and severity "none".
- Do not put $ or commas in numbers. total_loss is a number, irregularity_count is an integer, not strings.
- "minor" still counts as an irregularity (section incident_report) if the category is not routine_patrol or access_control.
- Do not invent keys. Do not change capitals or spelling of names, times and places.

## Example 1

Input:
SHIFT LOG - Harbor Supply Co
Officer: Dana Whitfield   Date: 2026-03-31
22:05 | North Gate | Rounds completed, all secure | loss $0.00 | no action needed
22:40 | Dock 3 | Delivery received, driver signed in | loss $0.00 | nothing further
23:15 | Warehouse B | Window broken, glass on floor | loss $350.00 | supervisor notified
01:20 | Yard | Two pallets of copper wire stolen | loss $6,200.00 | police called

Output:
{"site":"Harbor Supply Co","guard":"Dana Whitfield","shift_date":"2026-03-31","report_due":"2026-04-01","entries":[{"time":"22:05","location":"North Gate","category":"routine_patrol","section":"daily_activity","severity":"none"},{"time":"22:40","location":"Dock 3","category":"access_control","section":"daily_activity","severity":"none"},{"time":"23:15","location":"Warehouse B","category":"property_damage","section":"incident_report","severity":"minor"},{"time":"01:20","location":"Yard","category":"theft","section":"incident_report","severity":"critical"}],"irregularity_count":2,"total_loss":6550.0,"highest_severity":"critical","overall_status":"escalate"}

Why: window = property_damage, loss 350 < 500, no police, not theft -> minor. Pallets stolen = theft, loss 6200 >= 5000 -> critical.

## Example 2 (quiet shift)

Input:
SHIFT LOG - Quillon Depot
Officer: Marcus Odell   Date: 2026-02-28
18:10 | Main Lobby | Visitor signed in | loss $0 | no action needed
19:45 | Parking Level 2 | Patrol completed | loss $0 | no action needed

Output:
{"site":"Quillon Depot","guard":"Marcus Odell","shift_date":"2026-02-28","report_due":"2026-02-28","entries":[{"time":"18:10","location":"Main Lobby","category":"access_control","section":"daily_activity","severity":"none"},{"time":"19:45","location":"Parking Level 2","category":"routine_patrol","section":"daily_activity","severity":"none"}],"irregularity_count":0,"total_loss":0.0,"highest_severity":"none","overall_status":"all_routine"}

## Before answering

Run the checker if you can and fix every FIX: line. Check: entry count equals log entry count, count/total/highest/status/due all agree with the entries.
