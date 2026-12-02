---
name: s0880
description: Maintain a prisoner's identification and charges record from a jail booking packet, returning structured JSON.
---

# Maintain Prisoner Identification and Charges (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: full_name, booking_number, date_of_birth, sex, charges.
No markdown fences. No extra prose.

- full_name: copy the prisoner's full name exactly as written, with original capitalization.
- booking_number: copy exactly as written.
- date_of_birth: YYYY-MM-DD.
- sex: one of male, female, unknown.
- charges: array in input order. Each item has statute, description, degree.
  - statute: copy exactly.
  - description: copy exactly.
  - degree: one of felony, misdemeanor, infraction.

## Steps

1. Find the prisoner's full name, booking number, date of birth, and recorded sex.
2. Convert the date of birth to YYYY-MM-DD.
3. Map the sex cue: "male"/"sex: M" -> male; "female"/"sex: F" -> female; otherwise unknown.
4. List every charge in input order. For each, copy the statute and description exactly.
5. Map degree cue: "felony" or "class A/B felony" -> felony; "misdemeanor" or "class A misdemeanor" -> misdemeanor; "infraction" or "violation" -> infraction.
6. Check every required key is present and no extra keys exist.

## Traps (Do Not Do These)

- Do not change capitalization of names, statutes, or descriptions (e.g. keep "Dana R. Whitfield").
- Do not drop any charge, even if repeated.
- Do not invent a booking number; copy it from the packet.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Intake: Dana R. Whitfield, Booking BK-40217, DOB 03/14/1988, Sex: F.
Charges: PC 484(a) Theft of property (misdemeanor); PC 245(a)(1) Assault with a deadly weapon (felony).
Output:
{"full_name": "Dana R. Whitfield", "booking_number": "BK-40217", "date_of_birth": "1988-03-14", "sex": "female", "charges": [{"statute": "PC 484(a)", "description": "Theft of property", "degree": "misdemeanor"}, {"statute": "PC 245(a)(1)", "description": "Assault with a deadly weapon", "degree": "felony"}]}
