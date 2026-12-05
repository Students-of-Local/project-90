---
name: s0880
description: Build the normalized booking record (identification plus charge list with severity and status) from a jail intake register excerpt.
---

# Maintain Prisoner Identification and Charge Records (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object. No markdown fences, no prose.

{"booking_number": "<string>", "prisoner_name": "<string>", "date_of_birth": "<YYYY-MM-DD>", "facility": "<string>", "charges": [{"statute": "<string>", "description": "<string>", "severity": "felony|misdemeanor|infraction", "status": "pending|arraigned|dismissed"}], "charge_count": <integer>}

## Steps

1. Find the booking number, prisoner name, date of birth, and facility in the register excerpt.
2. Copy the booking number, prisoner name, and facility character for character, keeping the original capitalization.
3. Convert the date of birth from MM/DD/YYYY to YYYY-MM-DD.
4. List every charge line in input order. For each charge copy the statute and description exactly.
5. Set severity from the words in the charge line: `felony` or `F-class` means felony; `misdemeanor` or `M-class` means misdemeanor; `infraction` or `citation only` means infraction.
6. Set status from the words in the charge line: `pending` or `awaiting` means pending; `arraigned` or `arraignment held` means arraigned; `dismissed` or `nolle prosequi` means dismissed.
7. Set charge_count to the number of charge objects in the list.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop or merge charges, even when two share a statute.
- Do not change capitalization of names or facility names.
- Do not write the date of birth in MM/DD/YYYY form; use YYYY-MM-DD.
- Do not invent severity or status values outside the listed enums.

## Examples

### Example 1
Input:
Booking BK-0042193. Ruiz, Alma Delphine, DOB 03/14/1989, Harbor Point Jail.
Charges: PC 459 burglary, second degree, felony, arraigned. PC 484 petty theft, misdemeanor, pending.
Output:
{"booking_number": "BK-0042193", "prisoner_name": "Ruiz, Alma Delphine", "date_of_birth": "1989-03-14", "facility": "Harbor Point Jail", "charges": [{"statute": "PC 459", "description": "burglary, second degree", "severity": "felony", "status": "arraigned"}, {"statute": "PC 484", "description": "petty theft", "severity": "misdemeanor", "status": "pending"}], "charge_count": 2}
