---
name: s0853
description: Enter a prescription record into pharmacy database fields with exact normalized values.
---

# Enter Prescription Information Into Computer Databases

## Output Format

Return one JSON object with exactly these keys, in this order:
patient_name, drug_name, strength_mg, quantity, refills, prescriber_name, written_date, route

No markdown fences. No extra prose.

## Steps

1. Copy patient_name and prescriber_name character for character with their original capitalization (keep "Dr." if it is part of the name).
2. drug_name is ONLY the drug's name words exactly as they appear in THIS input, with original capitalization. Stop before the strength number. Never add words that are not in the input (do not add "hydrochloride", "sodium", etc. from memory). Do NOT include the strength, the unit (mg), the route, the form (tablet, capsule, ointment, cream) or the quantity. Example: "Insulin glargine 838 mg, ointment" gives drug_name "Insulin glargine".
3. strength_mg is a number in milligrams. Remove the unit text. Keep the digits exactly (2.5 stays 2.5).
4. quantity and refills are whole integers. "qty", "quantity" give quantity; "RF", "refills" give refills. If a thousands separator appears, keep every digit: 1,200 becomes 1200 and 233,000 becomes 233000.
5. written_date is YYYY-MM-DD. Keep the year, month and day as written.
6. route is one of: oral, topical, injection, other. Look at the WHOLE input for a route/form word (it often comes right after the strength, after a comma, e.g. "126 mg, ointment" or "575 mg, tablet"). Rules:
   - oral = the input contains ANY of: by mouth, oral, PO, tablet, capsule. A dosage form "tablet" or "capsule" ALWAYS means oral. Never answer other for these.
   - topical = the input contains ANY of: apply, applied to skin, topical, cream, ointment.
   - injection = the input contains ANY of: inject, injection, subcutaneous, IM.
   - other = ONLY when none of the words above appear anywhere (for example the input says "other route"). "other" is not a guess for unfamiliar drugs; it needs the absence of every word above.
   Check the lists in the order oral, topical, injection before ever choosing other.
7. Check every key is present and no extra key is added.

## Traps (Do Not Do These)

- Do not put the strength or "mg" inside drug_name.
- Do not add extra words to drug_name that the input does not contain.
- Do not answer "other" when tablet, capsule, by mouth, oral, ointment, cream, apply or topical appears.
- Do not change the capitalization of names, even at the start of the input.
- Do not drop digits when removing a thousands separator.
- Do not wrap output in ``` fences.
- Do not add keys that are not in the list.

## Examples

### Example 1
Input: Patient: Maria Lopez. Rx: Amoxicillin 500 mg by mouth, qty 30, refills 2. Prescriber Dr. Ellen Park. Written 2026-03-14.
Output:
{"patient_name": "Maria Lopez", "drug_name": "Amoxicillin", "strength_mg": 500, "quantity": 30, "refills": 2, "prescriber_name": "Dr. Ellen Park", "written_date": "2026-03-14", "route": "oral"}

### Example 2
Input: Patient: Harbor Supply Co. Rx: Hydrocortisone 2.5 mg apply to skin, quantity 1,200, refills 0. Prescriber Sam Reyes. Written 2026-01-02.
Output:
{"patient_name": "Harbor Supply Co", "drug_name": "Hydrocortisone", "strength_mg": 2.5, "quantity": 1200, "refills": 0, "prescriber_name": "Sam Reyes", "written_date": "2026-01-02", "route": "topical"}

### Example 3
Input: Ana Cruz - Rx for Warfarin sodium 250 mg, ointment. Written 2025-02-03 by Dr. Li Wen. qty 60, RF 1.
Output:
{"patient_name": "Ana Cruz", "drug_name": "Warfarin sodium", "strength_mg": 250, "quantity": 60, "refills": 1, "prescriber_name": "Dr. Li Wen", "written_date": "2025-02-03", "route": "topical"}

### Example 4
Input: Rx for Atorvastatin 40 mg, other route, for Tom Reed. Written 2026-04-09 by Dr. Mia Cho. quantity 2,350, refills 3.
Output:
{"patient_name": "Tom Reed", "drug_name": "Atorvastatin", "strength_mg": 40, "quantity": 2350, "refills": 3, "prescriber_name": "Dr. Mia Cho", "written_date": "2026-04-09", "route": "other"}

### Example 5 (tablet means oral)
Input: Jane Doe - Rx for Metformin 850 mg, tablet. Written 2025-06-11 by Dr. Omar Reyes. qty 90, RF 3.
Output:
{"patient_name": "Jane Doe", "drug_name": "Metformin", "strength_mg": 850, "quantity": 90, "refills": 3, "prescriber_name": "Dr. Omar Reyes", "written_date": "2025-06-11", "route": "oral"}

### Example 6 (capsule means oral)
Input: Sam Ito - Rx for Omeprazole 20 mg, capsule. Written 2025-08-21 by Dr. Eve Stone. qty 1,000, RF 0.
Output:
{"patient_name": "Sam Ito", "drug_name": "Omeprazole", "strength_mg": 20, "quantity": 1000, "refills": 0, "prescriber_name": "Dr. Eve Stone", "written_date": "2025-08-21", "route": "oral"}
