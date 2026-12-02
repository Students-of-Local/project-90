---
name: s0853
description: Enter a prescription record into pharmacy database fields with exact normalized values.
---

# Enter Prescription Information Into Computer Databases (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
patient_name, drug_name, strength_mg, quantity, refills, prescriber_name, written_date, route

No markdown fences. No extra prose.

## Steps

1. Copy patient_name, drug_name and prescriber_name character for character with their original capitalization.
2. strength_mg is a number in milligrams. Remove any unit text. Keep the digits exactly.
3. quantity and refills are whole integers. If a thousands separator appears, keep every digit: 1,200 becomes 1200.
4. written_date is YYYY-MM-DD. Keep the year, month and day as written.
5. route is one of: oral, topical, injection, other. Use the rule: oral means by mouth, PO, tablet or capsule; topical means applied to skin; injection means inject, subcutaneous or IM; anything else is other. This is an exact rule, not the everyday meaning of words.
6. Check every key is present and no extra key is added.

## Traps (Do Not Do These)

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
