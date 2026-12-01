---
name: cms1500-claim
description: Extract encounter and coverage facts into a small JSON record; a script computes line charges, total and copay.
---

# CMS-1500 Claim Extraction

You only EXTRACT. A script (not you) builds the claim, the total and the copay.
Your reply must contain exactly these fields and no others:

{"patient": "<name>", "payer": "<payer>", "date_of_service": "YYYY-MM-DD", "copay_type": "rate" or "flat", "copay_value": "<number>", "procedures": [{"cpt": "<code>", "charge": "<d.dd>"}]}

## Steps

1. Copy patient name and payer exactly as written.
2. Convert the date of service to YYYY-MM-DD.
3. Copay: if the input has a copay rate (e.g. copay_rate 0.20 or "20%"), set copay_type to "rate" and copay_value to the decimal fraction ("0.20"). If it has a flat dollar copay, set copay_type to "flat" and copay_value to the amount ("10.00"). copay_value is NEVER empty: always copy the copay figure the input gives.
4. For EVERY procedure in the input add one entry to procedures: its cpt code and its charge with two decimals, in the input order.
5. Do NOT output lines, total_charge, patient_copay or any computed number. Do NOT add other fields (no copay_rate, no copay_flat, no lines).
6. Do not invent codes, amounts or payers.

## Traps

- Reply with the JSON object only: no ``` fences, no prose.
- No currency symbols or thousands separators.
- Keep every procedure, even with a zero charge.
- Never leave copay_value blank.
- The field list is `procedures` (not `lines`) and you never do arithmetic.

## Examples

Input: Patient Ana Reyes; payer Northwind Health; date of service March 4 2024; procedures 99213 charge 120.00 and 36415 charge 15.50; copay rate 20%.
Output:
{"patient": "Ana Reyes", "payer": "Northwind Health", "date_of_service": "2024-03-04", "copay_type": "rate", "copay_value": "0.20", "procedures": [{"cpt": "99213", "charge": "120.00"}, {"cpt": "36415", "charge": "15.50"}]}

Input: {"copay_rate": "0.25", "date_of_service": "2023-02-07", "patient": "Okafor, Garo", "payer": "Harbor Mutual", "procedures": [{"charge": "163.92", "cpt": "71046"}]}
Output:
{"patient": "Okafor, Garo", "payer": "Harbor Mutual", "date_of_service": "2023-02-07", "copay_type": "rate", "copay_value": "0.25", "procedures": [{"cpt": "71046", "charge": "163.92"}]}

Input: Patient Li Chen; payer Bluebird Plan; date of service 2023-11-20; procedure 93000 charge 45.00; flat copay 10.00.
Output:
{"patient": "Li Chen", "payer": "Bluebird Plan", "date_of_service": "2023-11-20", "copay_type": "flat", "copay_value": "10.00", "procedures": [{"cpt": "93000", "charge": "45.00"}]}
