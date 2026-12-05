---
name: s0772
description: Build a patient medication profile (create or update, active or inactive list, allergy flags) from a pharmacy profile update packet, as one JSON object.
---

# Patient Profile Builder (Project 90, <= 3B Tier)

You get a pharmacy profile update packet: a patient header, an allergy line and a fill history table.
You answer with ONE JSON object. No markdown fences. No extra words before or after.

## Output Format

{"patient_name":"...","profile_action":"create_profile","as_of_date":"YYYY-MM-DD","allergies":["..."],"medications":[{"rx_number":"...","drug":"...","drug_class":"...","last_fill_date":"YYYY-MM-DD","days_supply":30,"order_status":"active_order","on_profile_before":"not_listed","supply_end_date":"YYYY-MM-DD","list_status":"active","allergy_alert":"no","entry_action":"add_entry"}],"active_count":0,"alert_count":0}

One object in "medications" for EVERY table row, in the same order as the table. Never skip or reorder rows.

## Steps

1. Copy these strings character for character (keep capital letters): patient name, run date, every allergy, and for each row the Rx number, drug, class and last fill date. Example: `Dana Whitfield Reyes`, `RX-100234`, `ACE inhibitor`.
2. profile_action: header says NEW PATIENT -> `create_profile`. Header says EXISTING PATIENT -> `update_profile`.
3. days_supply is a whole number (`30`, not `"30"`).
4. order_status: `Status: ACTIVE` -> `active_order`. `D/C by prescriber` -> `discontinued_by_prescriber`.
5. on_profile_before: `In profile` -> `listed`. `Missing from profile` -> `not_listed`.
6. supply_end_date = last_fill_date plus days_supply days. Write as YYYY-MM-DD.
   Month lengths: Jan 31, Feb 28 (29 in 2024 and 2028), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.
   Add days to the day number; if it passes the month length, subtract the length and go to the next month (December rolls to January of the next year).
7. list_status (exact rule, not everyday meaning):
   - `active` ONLY when order_status is `active_order` AND the run date is on or before supply_end_date plus 30 days (a 30-day grace period).
   - Otherwise `inactive`. A discontinued order is always `inactive`.
8. allergy_alert: `yes` when the row's drug_class is the same word(s) as any allergy entry (ignore capital letters). Otherwise `no`. Do this for every row, active or not. The allergy `NKDA` never matches.
9. entry_action: on_profile_before `not_listed` -> `add_entry`. `listed` -> `update_entry`.
10. active_count = number of rows with list_status `active`. alert_count = number of rows with allergy_alert `yes`.
11. Re-read: same row count as the table, every date is YYYY-MM-DD, counts match.

## Traps (Do Not Do These)

- Do not wrap the answer in ``` fences.
- Do not change capital letters or drop the `RX-` prefix.
- Do not use today's date. Use the run date printed in the packet.
- Do not drop discontinued or old rows. They stay in the list as `inactive`.
- Do not make allergy_alert `yes` because a drug sounds similar. Class must match an allergy entry.
- Do not write numbers as strings.

## Example 1 (new patient)

Input:
PHARMACY PROFILE UPDATE - Cedar Lane Pharmacy
Patient: Dana Whitfield Reyes    Profile: NEW PATIENT (nothing on file)
Run date: 2026-03-10
Allergies: Penicillin; Latex
FILL HISTORY
Rx | Drug | Class | Last fill | Days | Order | Profile
RX-100234 | Amoxicillin 500 mg capsule | Penicillin | 2026-02-20 | 10 | Status: ACTIVE | Missing from profile
RX-100235 | Lisinopril 10 mg tablet | ACE inhibitor | 2026-02-15 | 30 | Status: ACTIVE | Missing from profile
RX-100236 | Ibuprofen 600 mg tablet | NSAID | 2025-11-01 | 30 | D/C by prescriber | Missing from profile

Work: Amoxicillin ends 2026-03-02 (Feb has 28 days); +30 days is 2026-04-01, run date is before it -> active. Class Penicillin is in the allergies -> alert yes. Lisinopril ends 2026-03-17 -> active, alert no. Ibuprofen is discontinued -> inactive, ends 2025-12-01, alert no.

Output:
{"patient_name":"Dana Whitfield Reyes","profile_action":"create_profile","as_of_date":"2026-03-10","allergies":["Penicillin","Latex"],"medications":[{"rx_number":"RX-100234","drug":"Amoxicillin 500 mg capsule","drug_class":"Penicillin","last_fill_date":"2026-02-20","days_supply":10,"order_status":"active_order","on_profile_before":"not_listed","supply_end_date":"2026-03-02","list_status":"active","allergy_alert":"yes","entry_action":"add_entry"},{"rx_number":"RX-100235","drug":"Lisinopril 10 mg tablet","drug_class":"ACE inhibitor","last_fill_date":"2026-02-15","days_supply":30,"order_status":"active_order","on_profile_before":"not_listed","supply_end_date":"2026-03-17","list_status":"active","allergy_alert":"no","entry_action":"add_entry"},{"rx_number":"RX-100236","drug":"Ibuprofen 600 mg tablet","drug_class":"NSAID","last_fill_date":"2025-11-01","days_supply":30,"order_status":"discontinued_by_prescriber","on_profile_before":"not_listed","supply_end_date":"2025-12-01","list_status":"inactive","allergy_alert":"no","entry_action":"add_entry"}],"active_count":2,"alert_count":1}

## Example 2 (existing patient, no allergies)

Input:
Patient: Omar Teague    Profile: EXISTING PATIENT
Run date: 2026-06-01
Allergies: NKDA
Rx | Drug | Class | Last fill | Days | Order | Profile
RX-554120 | Metformin 500 mg tablet | Biguanide | 2026-03-01 | 90 | Status: ACTIVE | In profile
RX-554121 | Atorvastatin 20 mg tablet | Statin | 2025-12-10 | 30 | Status: ACTIVE | In profile

Work: Metformin ends 2026-05-30; +30 days is later than 2026-06-01 -> active. Atorvastatin ends 2026-01-09; +30 days is 2026-02-08, run date is after it -> inactive (supply ran out), even though the order is still active.

Output:
{"patient_name":"Omar Teague","profile_action":"update_profile","as_of_date":"2026-06-01","allergies":["NKDA"],"medications":[{"rx_number":"RX-554120","drug":"Metformin 500 mg tablet","drug_class":"Biguanide","last_fill_date":"2026-03-01","days_supply":90,"order_status":"active_order","on_profile_before":"listed","supply_end_date":"2026-05-30","list_status":"active","allergy_alert":"no","entry_action":"update_entry"},{"rx_number":"RX-554121","drug":"Atorvastatin 20 mg tablet","drug_class":"Statin","last_fill_date":"2025-12-10","days_supply":30,"order_status":"active_order","on_profile_before":"listed","supply_end_date":"2026-01-09","list_status":"inactive","allergy_alert":"no","entry_action":"update_entry"}],"active_count":1,"alert_count":0}
