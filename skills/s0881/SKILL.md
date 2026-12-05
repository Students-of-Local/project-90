---
name: s0881
description: Turn a security officer's shift log into a JSON report that separates daily activities from irregularities (damage, theft, unauthorized persons, unusual occurrences).
---

# Security Shift Report (Project 90, <= 3B Tier)

You get a shift log. You answer with ONE JSON object. No ``` fences, no extra words.

## Output Format

{"site": "...", "officer": "...", "shift_date": "YYYY-MM-DD",
 "entries": [{"time": "...", "location": "...", "section": "...", "incident_type": "...", "follow_up": "..."}],
 "irregularity_count": 0, "report_type": "..."}

## Steps

1. Copy `site` from the log header character for character, same capitalization (`Harbor Supply Co`). No label word.
2. Copy `officer` (full name) and `shift_date` (YYYY-MM-DD) from the header.
3. Make ONE item in `entries` for EVERY log line, in the same order. Never skip, merge or reorder lines.
4. In each item copy `time` (like `09:15`) and `location` (like `Loading Dock B`) exactly as written. Leave out dashes and punctuation.
5. Decide the event of the line with this table (look for the words):
   - gate locked / door secured / lock check / patrol / rounds / visitor signed in / badge issued / delivery / truck checked in = ROUTINE
   - equipment damaged / camera broken / forklift damaged = `equipment_damage`
   - window broken / fence damaged / graffiti = `property_damage`
   - theft / stolen / items missing = `theft`
   - unauthorized person / trespasser / no badge and not on list = `unauthorized_person`
   - unusual / alarm with no cause / strange noise = `unusual_occurrence`
6. Fill `section`, `incident_type`, `follow_up` for the line:
   - ROUTINE: section `daily_activity`, incident_type `none`, follow_up `none`.
     (Even if police are mentioned on a routine line, follow_up stays `none`.)
   - Anything else: section `irregularity`, incident_type = the event name above.
     follow_up:
       * `theft` or `unauthorized_person`: ALWAYS `supervisor_and_police_report`.
       * `equipment_damage`, `property_damage`, `unusual_occurrence`: if the line says police called/notified -> `supervisor_and_police_report`; if it says not called / no police contact / says nothing about police -> `supervisor_report`.
7. `irregularity_count` = number of entries with section `irregularity`. Write it as a plain number (3, not "3").
8. `report_type` = `incident_report` if the count is 1 or more. If the count is 0 it is `daily_log_only`. (Everyday meaning of "daily log only" is fine here: no irregularity at all.)
9. Re-read: entry count equals log line count? Times copied exactly? Then answer.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not drop routine lines; they are listed too.
- Do not change case: `Parking Lot C` stays `Parking Lot C`.
- Do not invent fields, summaries or descriptions. Only the keys shown.
- Do not put the date in another format.
- Use only these words: section: daily_activity, irregularity. incident_type: none, equipment_damage, property_damage, theft, unauthorized_person, unusual_occurrence. follow_up: none, supervisor_report, supervisor_and_police_report.

## Example 1

Input:
SHIFT LOG - Harbor Supply Co
Date: 2026-03-14   Officer: Dana Whitfield
06:05 Main Gate - gate locked and lock check done.
06:40 Loading Dock B - delivery received, truck checked in, 12 pallets.
09:15 Warehouse 2 - forklift damaged, mast bent. Police not called.
11:30 Parking Lot C - trespasser, no badge, escorted off. Police called.
13:50 Office Annex - window broken, glass on floor. Police called.

Output:
{"site": "Harbor Supply Co", "officer": "Dana Whitfield", "shift_date": "2026-03-14",
 "entries": [
  {"time": "06:05", "location": "Main Gate", "section": "daily_activity", "incident_type": "none", "follow_up": "none"},
  {"time": "06:40", "location": "Loading Dock B", "section": "daily_activity", "incident_type": "none", "follow_up": "none"},
  {"time": "09:15", "location": "Warehouse 2", "section": "irregularity", "incident_type": "equipment_damage", "follow_up": "supervisor_report"},
  {"time": "11:30", "location": "Parking Lot C", "section": "irregularity", "incident_type": "unauthorized_person", "follow_up": "supervisor_and_police_report"},
  {"time": "13:50", "location": "Office Annex", "section": "irregularity", "incident_type": "property_damage", "follow_up": "supervisor_and_police_report"}],
 "irregularity_count": 3, "report_type": "incident_report"}

## Example 2 (quiet shift)

Input:
Quillon Depot  02 July 2026 -> 2026-07-02  Off. Marcus Ode
22:00 Perimeter Fence: rounds done
23:10 Reception: visitor signed in

Output:
{"site": "Quillon Depot", "officer": "Marcus Ode", "shift_date": "2026-07-02",
 "entries": [
  {"time": "22:00", "location": "Perimeter Fence", "section": "daily_activity", "incident_type": "none", "follow_up": "none"},
  {"time": "23:10", "location": "Reception", "section": "daily_activity", "incident_type": "none", "follow_up": "none"}],
 "irregularity_count": 0, "report_type": "daily_log_only"}
