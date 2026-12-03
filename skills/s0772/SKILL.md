---
name: s0772
description: Establish a new pharmacy patient profile or maintain an existing one from a profile sheet, deciding what happens to every medication and counting the active medication list.
---

# Patient Profile and Medication List (Project 90, <= 3B Tier)

Input: a pharmacy profile sheet with a patient header, allergies, the current medication list (or a new-patient notice) and incoming orders.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{
  "patient_name": "<copy>",
  "patient_id": "<copy>",
  "profile_action": "establish_new_profile" or "maintain_existing_profile",
  "profile_updated": "YYYY-MM-DD",
  "profile_review": [ {"drug": "<copy>", "status": "continue|strength_changed|removed"} ],
  "order_results": [ {"drug": "<copy>", "result": "<one of 6 values>"} ],
  "active_medication_count": <integer>
}

## Steps

1. Copy the patient name and patient ID character for character (keep capital letters, hyphens, digits). Example: `Marta Quillon`, `PT-48213`.
2. Copy the update date as YYYY-MM-DD.
3. profile_action: if the sheet says no profile on file / new patient registration, use `establish_new_profile`. Otherwise use `maintain_existing_profile`.
4. Write down the allergy names. "none", "NKDA" or blank means no allergies.
5. Write down the CURRENT medication list (drug + strength). A new patient has none, so profile_review is `[]`.
6. Go through the incoming orders ONE BY ONE in sheet order. For each, pick the result with the rules below. The FIRST rule that matches wins.
7. Fill profile_review: one entry per drug on the current list, in list order (rules below).
8. Count active medications (rule below). Write the JSON.

## Order result rules (first match wins)

Matching drug names ignores capital letters (`LISINOPRIL` = `Lisinopril`). Strengths are equal when number and unit are the same (`10mg` = `10 MG` = `10 mg`).

1. Drug name is on the allergy list AND the order is not a discontinue -> `allergy_hold`.
2. Order is a discontinue: drug is on the current list -> `remove_from_profile`; drug is NOT on the list -> `pharmacist_review`.
3. Drug is NOT on the current list: order is a new prescription -> `add_to_profile`; refill or dose change -> `pharmacist_review` (cannot refill or change what is not on file).
4. Drug IS on the current list and the order strength equals the listed strength -> `no_change`.
5. Drug IS on the current list and the strength is different -> `update_strength`.

Note: `no_change` means ONLY same drug and same strength already on the list. `pharmacist_review` means a human must look; do not add or remove anything for it. `allergy_hold` does not add anything.

## profile_review rules (for each drug on the current list)

- Some order for that drug has result `remove_from_profile` -> `removed`.
- Else some order for that drug has result `update_strength` -> `strength_changed`.
- Else -> `continue` (also when there was no order, a refill, or a hold).

## Count rule

active_medication_count = (number of profile_review entries that are NOT `removed`) + (number of order results equal to `add_to_profile`).

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not drop, sort or merge entries: order_results has one entry per order, profile_review one per listed drug, same order as the sheet.
- Copy drug names exactly as written in that section (capital letters, spaces). Do not add the strength to the drug name.
- Do not add a profile_review entry for drugs that were only on the orders.
- The count is a number, not a string. Never count removed drugs, held drugs or review drugs.
- Do not invent fields.

## Example 1 (existing profile)

Input:
PHARMACY PATIENT PROFILE - Harbor Street Pharmacy
Patient: Marta Quillon   ID: PT-48213
Profile status: Existing profile on file
Date of update: 2025-03-14
Allergies: Sulfamethoxazole
CURRENT MEDICATION LIST
- Lisinopril 10 mg daily
- Metformin 500 mg twice daily
- Atorvastatin 20 mg nightly
INCOMING ORDERS
1. Lisinopril 20 mg - dose change
2. Metformin 500 mg - refill
3. Atorvastatin 20 mg - discontinue
4. Sertraline 50 mg - new prescription
5. Sulfamethoxazole 800 mg - new prescription
6. Amlodipine 5 mg - refill

Work: 1 on list, 10 mg vs 20 mg -> update_strength. 2 same strength -> no_change. 3 -> remove_from_profile. 4 not on list, new -> add_to_profile. 5 allergy -> allergy_hold. 6 refill not on list -> pharmacist_review. Count: 2 kept + 1 added = 3.

Output:
{"patient_name": "Marta Quillon", "patient_id": "PT-48213", "profile_action": "maintain_existing_profile", "profile_updated": "2025-03-14", "profile_review": [{"drug": "Lisinopril", "status": "strength_changed"}, {"drug": "Metformin", "status": "continue"}, {"drug": "Atorvastatin", "status": "removed"}], "order_results": [{"drug": "Lisinopril", "result": "update_strength"}, {"drug": "Metformin", "result": "no_change"}, {"drug": "Atorvastatin", "result": "remove_from_profile"}, {"drug": "Sertraline", "result": "add_to_profile"}, {"drug": "Sulfamethoxazole", "result": "allergy_hold"}, {"drug": "Amlodipine", "result": "pharmacist_review"}], "active_medication_count": 3}

## Example 2 (new patient)

Input:
NEW PATIENT REGISTRATION - Cedar Point Pharmacy
Name: Dev Anand Rao   Patient ID: PT-90377
No profile on file - new patient
Date: 2025-06-02
Allergies: none reported
Medications reported at intake:
  Levothyroxine 50 mcg - new prescription
  Albuterol 90 mcg - new prescription

Output:
{"patient_name": "Dev Anand Rao", "patient_id": "PT-90377", "profile_action": "establish_new_profile", "profile_updated": "2025-06-02", "profile_review": [], "order_results": [{"drug": "Levothyroxine", "result": "add_to_profile"}, {"drug": "Albuterol", "result": "add_to_profile"}], "active_medication_count": 2}
