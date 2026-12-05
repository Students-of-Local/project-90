---
name: s0880
description: Turn one jail booking sheet plus court notes into a JSON inmate record (identification, every charge with level and status, active count, most serious active level).
---

# Inmate Identification and Charges Record (Project 90, <= 3B Tier)

You keep the record of one inmate. Read the booking sheet and the court notes, then answer with ONE JSON object.

## Output Format

Only the JSON object. No ``` fences. No words before or after. Keys in this order:

{"inmate_name":"...","inmate_id":"...","birth_date":"YYYY-MM-DD","booking_date":"YYYY-MM-DD","charges":[{"statute":"...","description":"...","level":"felony","status":"pending"}],"active_charge_count":0,"most_serious_active_level":"none"}

## Steps

1. inmate_name: copy the name from the Name / Inmate / Subject field, character for character, same order and capitals (keep `Okafor, Dennis Ray` as is; never turn it into `Dennis Ray Okafor`).
2. inmate_id: copy the booking number (Booking No, Inmate ID, Jacket) with its prefix and dash, e.g. `BK-204518`. Not the label.
3. birth_date and booking_date: the sheet writes MM/DD/YYYY (month FIRST). Write YYYY-MM-DD with two digits for month and day.
   - `04/07/1990` becomes `1990-04-07` (April 7). Never swap month and day.
   - `3/5/2025` becomes `2025-03-05`.
   - Do not use the booking time, release date, court date or hearing date. birth_date = DOB / Date of Birth. booking_date = Booked / Booking Date / Arrest-Booked date.
4. charges: one entry for EVERY charge on the sheet, in the order the sheet lists them. Never drop, merge, reorder or add one, even a dismissed one.
   - statute: the code citation (letters + digits, like `PC 459.2`, `VC 21453`, `PC 647(f)`). Copy exactly.
   - description: the charge title words (like `Burglary in the Second Degree`). Copy exactly with the same capitals. Do not put the statute, level or status inside it.
   - level: use the table below.
   - status: use the table below, from the court notes for that charge.
5. active_charge_count: count the charges whose status is `pending` or `convicted`. A `dismissed` charge is not counted.
6. most_serious_active_level: look only at active charges (pending or convicted). Rank felony > misdemeanor > infraction. Write the highest one. If no charge is active write `none`.
7. Check: charges list length equals the number of charges on the sheet; count and top level agree with the entries.

## Level table (word on the sheet -> value)

- `felony` or `FEL` -> felony
- `misdemeanor` or `MISD` -> misdemeanor
- `infraction` or `INF` -> infraction

## Status table (word in the court notes -> value)

- `pending`, `hearing set`, `awaiting trial` -> pending
- `convicted`, `pleaded guilty`, `found guilty` -> convicted
- `dismissed`, `dropped`, `nolle prosequi` -> dismissed

Note: `convicted` also covers `pleaded guilty` (no trial needed). `dismissed` also covers `dropped`. A charge with several notes takes its LAST (most recent) note. Match the note to the right charge by count number (Ct 2), statute, or title.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not change capitals or spelling of the name, id, statute or title.
- Do not copy the level word (`FEL`) or status word into description.
- Do not write numbers as strings: active_charge_count is `2`, not `"2"`.
- Do not invent fields. Do not leave out a dismissed charge.
- Do not use any value outside the tables (no `guilty`, `open`, `misd`).

## Examples

### Example 1
Input:
COUNTY DETENTION CENTER - BOOKING SHEET
Name: Okafor, Dennis Ray      Booking No: BK-204518
DOB: 04/07/1990               Booked: 03/14/2025
Charges:
 1. PC 459.2   Burglary in the Second Degree   FEL
 2. PC 647(f)  Public Intoxication             MISD
 3. VC 21453   Failure to Stop at Red Signal   INF
Court notes: Ct 1 pleaded guilty 03/20. Ct 2 dropped by DA. Ct 3 hearing set.

Output:
{"inmate_name":"Okafor, Dennis Ray","inmate_id":"BK-204518","birth_date":"1990-04-07","booking_date":"2025-03-14","charges":[{"statute":"PC 459.2","description":"Burglary in the Second Degree","level":"felony","status":"convicted"},{"statute":"PC 647(f)","description":"Public Intoxication","level":"misdemeanor","status":"dismissed"},{"statute":"VC 21453","description":"Failure to Stop at Red Signal","level":"infraction","status":"pending"}],"active_charge_count":2,"most_serious_active_level":"felony"}

### Example 2 (everything dismissed)
Input:
Inmate: Lindqvist, Marta | ID JL-77310 | Born 11/23/1984 | Booking date 01/05/2026
HS 11350 - Possession of a Controlled Substance (felony)
Update: charge HS 11350 dismissed.

Output:
{"inmate_name":"Lindqvist, Marta","inmate_id":"JL-77310","birth_date":"1984-11-23","booking_date":"2026-01-05","charges":[{"statute":"HS 11350","description":"Possession of a Controlled Substance","level":"felony","status":"dismissed"}],"active_charge_count":0,"most_serious_active_level":"none"}
