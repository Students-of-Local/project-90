---
name: s0772
description: Build or update a pharmacy patient profile from a worksheet and return a JSON medication list with actions, statuses and refill due dates.
---

# Pharmacy Patient Profile (Project 90, <= 3B Tier)

You read a pharmacy worksheet: patient header, allergies, the medications already on the profile, and dispensing records. You return ONE JSON object. No markdown fences, no extra words.

## Output Format

{"patient_name": "...", "date_of_birth": "YYYY-MM-DD", "profile_action": "establish", "allergies": ["..."], "medications": [{"drug": "...", "strength": "...", "action": "add", "status": "active", "refill_due": "YYYY-MM-DD", "allergy_flag": "none"}], "active_count": 0}

Keys are exactly these. One entry in `medications` per dispensing record, in the same order as the worksheet.

## Steps

1. Copy `patient_name` character for character (keep capitals and hyphens, for example `Marlene Ortiz-Bell`).
2. `date_of_birth`: the DOB as YYYY-MM-DD.
3. `profile_action`: `establish` if the worksheet says new patient / no profile on file. `maintain` if the patient is returning / has an existing profile.
4. `allergies`: copy each allergy name exactly, in order. No allergies: `[]`.
5. For each dispensing record, in order:
   - `drug` and `strength`: copy exactly (`Zestril`, `10 mg`). Drug has no strength in it.
   - `refill_due` = fill date + days supply (see Date math below).
   - A record is on the profile if its drug name is in the "meds on file" list (ignore capitals).
   - If the record says discontinued / stopped / d/c:
     - `status` = `inactive`
     - `action` = `remove` if on the profile, else `skip`
   - Otherwise (filled / dispensed):
     - `action` = `update` if on the profile, else `add`
     - `status` = `lapsed` if `refill_due` is MORE than 30 days before the worksheet date, else `active`. (Exactly 30 days is still `active`. A refill_due after the worksheet date is `active`.)
   - `allergy_flag` = `review` if the generic ingredient is the same word as any allergy (ignore capitals), else `none`. Brand names do not count; use the generic name.
6. `active_count` = how many entries have status `active`. (lapsed and inactive are not counted.)
7. Check: every enum word is spelled as listed above; every date has the form YYYY-MM-DD with two-digit month and day.

## Date math (refill_due)

Add the days to the fill date, moving month by month.
Days in month: Jan 31, Feb 28 (29 in 2024 and 2028), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.
Method: days left in the fill month = month length - fill day. Subtract that from the days supply, then keep subtracting whole months until what remains is no more than the next month's length. The remainder is the day of the month.
If the year passes December, the next year starts at January.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop discontinued records; they stay in the list with action remove or skip.
- Do not reorder records or merge them.
- Do not put the strength inside `drug`.
- Do not use the brand name for the allergy check.
- Do not change capitalization of names, drugs or allergies.
- A returning patient still gets `add` for a filled drug that is not in the meds on file.
- Numbers are JSON numbers: `active_count` is `2`, not `"2"`.

## Example 1 (new patient)

Input:
PHARMACY PROFILE WORKSHEET   Date: 2025-03-10
Patient: Marlene Ortiz-Bell   DOB: 1958-07-22
Status: New patient - no profile on file
Allergies: Penicillin; Sulfa
Meds on file: (none)
Dispensing records:
1. Zestril 10 mg (generic: lisinopril) - filled 2025-02-20, 30 days supply
2. Pen-Vee K 250 mg (generic: penicillin) - filled 2025-03-01, 30 days supply
3. Norvasc 5 mg (generic: amlodipine) - discontinued by prescriber; last filled 2024-12-20, 30 days supply

Work:
1. 2025-02-20 + 30: 8 days left in February, 22 more is 2025-03-22. 03-22 is after 03-10, so active. Not on profile: add. lisinopril is not an allergy: none.
2. 2025-03-01 + 30 = 2025-03-31. active, add. penicillin equals allergy Penicillin: review.
3. discontinued: inactive. Not on profile: skip. 2024-12-20 + 30 = 2025-01-19.
4. Two entries are active, so active_count is 2.

Output:
{"patient_name": "Marlene Ortiz-Bell", "date_of_birth": "1958-07-22", "profile_action": "establish", "allergies": ["Penicillin", "Sulfa"], "medications": [{"drug": "Zestril", "strength": "10 mg", "action": "add", "status": "active", "refill_due": "2025-03-22", "allergy_flag": "none"}, {"drug": "Pen-Vee K", "strength": "250 mg", "action": "add", "status": "active", "refill_due": "2025-03-31", "allergy_flag": "review"}, {"drug": "Norvasc", "strength": "5 mg", "action": "skip", "status": "inactive", "refill_due": "2025-01-19", "allergy_flag": "none"}], "active_count": 2}

## Example 2 (returning patient)

Input:
PROFILE UPDATE   Date: 2025-06-15
Patient: Tomas Reilly Nguyen   DOB: 1949-11-03
Status: Returning patient, existing profile
Allergies: none reported
Meds on file: Glucophage, Lasix, Lipitor
Records:
1. Glucophage 500 mg (generic: metformin) - dispensed 2025-05-01, 90 days supply
2. Lasix 40 mg (generic: furosemide) - dispensed 2025-03-01, 30 days supply
3. Lipitor 20 mg (generic: atorvastatin) - d/c; last fill 2025-04-10, 30 days supply

Work:
1. 2025-05-01 + 90: May has 31 (30 left), June 30 (60), July 30 (90) = 2025-07-30. On profile: update. active.
2. 2025-03-01 + 30 = 2025-03-31. From 03-31 to 06-15 is 76 days, more than 30: lapsed. update.
3. discontinued, on profile: remove, inactive. 2025-04-10 + 30 = 2025-05-10.
4. One active, so active_count is 1. No allergies, so allergies is [].

Output:
{"patient_name": "Tomas Reilly Nguyen", "date_of_birth": "1949-11-03", "profile_action": "maintain", "allergies": [], "medications": [{"drug": "Glucophage", "strength": "500 mg", "action": "update", "status": "active", "refill_due": "2025-07-30", "allergy_flag": "none"}, {"drug": "Lasix", "strength": "40 mg", "action": "update", "status": "lapsed", "refill_due": "2025-03-31", "allergy_flag": "none"}, {"drug": "Lipitor", "strength": "20 mg", "action": "remove", "status": "inactive", "refill_due": "2025-05-10", "allergy_flag": "none"}], "active_count": 1}
