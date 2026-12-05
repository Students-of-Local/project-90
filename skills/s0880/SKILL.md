---
name: s0880
description: Turn a jail booking sheet into a normalized prisoner identification and charges record.
---

# Prisoner Identification and Charges Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"full_name": ..., "date_of_birth": ..., "sex": ..., "booking_number": ..., "charges": [...]}

Each charge is {"statute": ..., "description": ..., "degree": ...}.
No markdown fences. No extra prose.

## Steps

1. Find the prisoner's full name. Copy it exactly with its original capitalization.
2. Find the date of birth. Write it as YYYY-MM-DD.
3. Find the sex marker. Map M or Male to "male", F or Female to "female", X or Unknown to "unspecified".
4. Find the booking number. Copy it exactly, including any letter prefix.
5. For each listed charge, copy the statute and description exactly as written.
6. Set degree: felony, misdemeanor, or infraction. Use the label on the sheet.
7. Keep the charges in the order they appear on the sheet.

## Traps (Do Not Do These)

- Do not change capitalization of names or descriptions.
- Do not drop any charge.
- Do not invent a booking number.
- Do not output a date in any form other than YYYY-MM-DD.

## Examples

### Example 1
Input:
Booking sheet BK-2291045. Name: Winstead, Delora. DOB 04/17/1988. Sex F.
Charges: PC 484(a) Petty theft (misdemeanor); PC 148 Resisting an officer (misdemeanor).
Output:
{"full_name": "Winstead, Delora", "date_of_birth": "1988-04-17", "sex": "female", "booking_number": "BK-2291045", "charges": [{"statute": "PC 484(a)", "description": "Petty theft", "degree": "misdemeanor"}, {"statute": "PC 148", "description": "Resisting an officer", "degree": "misdemeanor"}]}
