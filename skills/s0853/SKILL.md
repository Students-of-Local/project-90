---
name: s0853
description: Enter a prescription record into a structured database entry as JSON.
---

# Enter Prescription Information (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order:

{"patient_name": "", "drug_name": "", "strength_mg": 0, "dose_units": 0, "frequency_per_day": 0, "quantity": 0, "refills": 0, "prescriber_name": ""}

No markdown fences. No extra keys. No prose.

## Steps

1. Find the patient name. Copy it exactly.
2. Find the drug name. Copy it exactly.
3. Find the strength in mg. Write a number only.
4. Find units per dose. Write an integer.
5. Find doses per day (frequency). Write an integer.
6. Find total quantity dispensed. Write an integer.
7. Find refills authorized. Write an integer (0 if none stated).
8. Find the prescriber name. Copy it exactly.
9. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write strength as a string; write 500, not "500 mg".
- Do not add keys that are not in the skeleton.
- Do not guess a missing refill count; use 0.

## Examples

### Example 1
Input: Rx for Mara Vance: Cefalexin 250 mg, take 1 capsule 4 times daily, dispense 40, refills 1. Prescriber: Dr. Hal Kestrel.
Output:
{"patient_name": "Mara Vance", "drug_name": "Cefalexin", "strength_mg": 250, "dose_units": 1, "frequency_per_day": 4, "quantity": 40, "refills": 1, "prescriber_name": "Dr. Hal Kestrel"}

### Example 2
Input: Tobin Greer, Metformin 850 mg, 1 tablet twice a day, qty 60, no refills. Dr. InesParr.
Output:
{"patient_name": "Tobin Greer", "drug_name": "Metformin", "strength_mg": 850, "dose_units": 1, "frequency_per_day": 2, "quantity": 60, "refills": 0, "prescriber_name": "Dr. Ines Parr"}
