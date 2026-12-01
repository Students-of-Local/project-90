---
name: s0880
description: Turn a short note about a prisoner into a JSON record of identification and charges.
---

# Maintain Prisoner Identification and Charges Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"booking_id": "...", "prisoner_name": "...", "date_of_birth": "YYYY-MM-DD", "charges": [{"description": "...", "severity": "felony"}]}

## Steps

1. Find the booking ID, prisoner name, and date of birth in the note. Copy them exactly as written.
2. Find every charge in the note, in the order it appears.
3. For each charge, copy its description exactly as written.
4. For each charge, set severity to one of: felony, misdemeanor, infraction. Use the word the note uses for that charge.
5. Check: every key is present, severity is one of the three allowed words, and the output is valid JSON.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the template.
- Do not change the spelling, case, or punctuation of names or charge text.
- Do not invent a severity. Use only what the note states.
- Do not drop a charge, even if it looks minor.

## Examples

### Example 1
Input:
Booking BK-40712. Prisoner Dana Morrow, born 1988-03-14. Charged with theft under $500, a misdemeanor.
Output:
{"booking_id": "BK-40712", "prisoner_name": "Dana Morrow", "date_of_birth": "1988-03-14", "charges": [{"description": "theft under $500", "severity": "misdemeanor"}]}

### Example 2
Input:
Booking BK-55031. Prisoner Lee Varga, born 1975-11-02. Charges: burglary in the second degree, felony; trespass, infraction.
Output:
{"booking_id": "BK-55031", "prisoner_name": "Lee Varga", "date_of_birth": "1975-11-02", "charges": [{"description": "burglary in the second degree", "severity": "felony"}, {"description": "trespass", "severity": "infraction"}]}
